#!/usr/bin/env python3
"""Summarize rule violations per prompt: raw output vs after the one retry. Works on old and new predictions.

    python summarize_rules.py results/baseline-<jobid> --cases ../../data_pipeline/dev/dev_cases.jsonl [--cases data/pilot_cases.jsonl]
    python summarize_rules.py results/runA results/runB --cases data/pilot_cases.jsonl

Writes rules_summary.md in each results folder and prints it. Violations are recomputed from the saved cards with
rule_checker.py, so runs made before the checker existed can be compared too. Rows whose client is shown as an example
in that prompt (`example_in_prompt`) are listed separately and left out of the headline rates.
No gold labels are used: these are rule violations, not accuracy.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from rule_checker import check_card, hard_violations


def load_notes(paths: list[Path]) -> dict[str, dict[int, str]]:
    out = {}
    for p in paths:
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                c = json.loads(line)
                out[str(c["case_id"])] = {n["note_idx"]: " ".join(n["text"].split()) for n in c["notes"]}
    return out


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}% ({a}/{b})" if b else "n/a"


def summarize(run: Path, notes: dict[str, dict[int, str]]) -> str:
    rows = [json.loads(line) for line in (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    skipped = Counter()
    for r in rows:
        if r.get("error") or "card" not in r:
            skipped["error"] += 1
        elif r["case_id"] not in notes:
            skipped["case not in --cases"] += 1
        else:
            by_prompt[r["prompt"]].append(r)
    lines = [f"# Rule violations: {run.name}", "", "Hard = would trigger a retry. Raw = the first output (the baseline). "
             "Final = the retry if it has fewer hard violations. Rows where the client is an example in the prompt are excluded here.", ""]
    lines += ["| prompt | cases | raw: any hard violation | retried | final: any hard violation | mean hard violations raw -> final |", "|---|---|---|---|---|---|"]
    detail = []
    for name, rs in sorted(by_prompt.items()):
        main_rows = [r for r in rs if not r.get("example_in_prompt")]
        raw_n = fin_n = retried = 0
        raw_sum = fin_sum = 0
        codes: Counter = Counter()
        for r in main_rows:
            n = notes[r["case_id"]]
            raw_h = hard_violations(check_card(r["card"], n))
            for v in raw_h:
                codes[v["code"]] += 1
            final_card = r.get("final_card") or r["card"]
            fin_h = hard_violations(check_card(final_card, n)) if final_card != r["card"] else raw_h
            raw_n += bool(raw_h)
            fin_n += bool(fin_h)
            retried += bool(r.get("retried"))
            raw_sum += len(raw_h)
            fin_sum += len(fin_h)
        k = len(main_rows)
        lines.append(f"| {name} | {k} | {pct(raw_n, k)} | {pct(retried, k)} | {pct(fin_n, k)} | "
                     f"{raw_sum / k:.1f} -> {fin_sum / k:.1f} |" if k else f"| {name} | 0 | | | | |")
        detail.append(f"- **{name}** raw violations by rule: " + (", ".join(f"{c} {n}" for c, n in codes.most_common()) or "none"))
        ex = [r["case_id"] for r in rs if r.get("example_in_prompt")]
        if ex:
            detail.append(f"  - not scored (client is an example in this prompt): cases {', '.join(ex)}")
    lines += [""] + detail
    if skipped:
        lines += ["", "Skipped rows: " + ", ".join(f"{k} {v}" for k, v in skipped.items())]
    text = "\n".join(lines) + "\n"
    (run / "rules_summary.md").write_text(text, encoding="utf-8")
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--cases", nargs="+", type=Path, required=True)
    a = ap.parse_args()
    notes = load_notes(a.cases)
    for run in a.runs:
        print(summarize(run, notes))


if __name__ == "__main__":
    main()
