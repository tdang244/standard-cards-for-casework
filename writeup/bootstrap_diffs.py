#!/usr/bin/env python3
"""Paired bootstrap for the differences between two runs on the same cases (the intervals in the report's tables).

    python3 writeup/bootstrap_diffs.py <run A> <run B> [<run A2> <run B2> ...] [--split test] [--cases FILE]

Each run is a folder with `predictions.jsonl` (the model's cards) and `gold_scores.csv`
(written by data_pipeline/pipeline/scoring/score_vs_gold.py). The script prints B minus A for each measure and the
middle 95% of that difference over 5,000 resamples of the cases (the same resampled cases are used for both runs,
so the comparison is paired). Rule mistakes are recomputed with Qwen3-8B/baseline/rule_checker.py, so the
test cases file is needed (default: data_pipeline/<split>/<split>_cases.jsonl).

Example (32B LoRA v2 + DPO minus 32B prompted):
    python3 writeup/bootstrap_diffs.py runs/32B_prompted runs/32B_v2_dpo --split test

An interval that excludes zero is marked with *. The comparisons are not corrected for multiple comparisons.
Standard library only.
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Qwen3-8B" / "baseline"))
from rule_checker import check_card, hard_violations  # noqa: E402

# label, numerator column, denominator column (None = per card), kind
MEASURES = [
    ("Rule mistakes per card", "rules", None, "mean"),
    ("Cards with any rule mistake (pts)", "any_rule", None, "pctN"),
    ("Seen quote backed by a label (pts)", "seen_supported", "n_seen_parsed", "pct"),
    ("Cue named matches the label (pts)", "cue_ok", "cue_n", "pct"),
    ("Can't tell line is a real open item (pts)", "cant_grounded", "cant_item_lines", "pct"),
    ("Can't tell items per card", "cant_item_lines", None, "mean"),
    ("Key's Can't tell items also raised (pts)", "gold_cant_hit", "gold_cant_n", "pct"),
    ("Crises raised (count)", "crisis_hit", None, "sum"),
    ("Question about an open item (pts)", "question_open", None, "pctN"),
]


def load_notes(cases_path):
    notes = {}
    for line in open(cases_path):
        c = json.loads(line)
        notes[str(c["case_id"])] = {n["note_idx"]: " ".join(n["text"].split()) for n in c["notes"]}
    return notes


def load_run(run, notes):
    rows = {}
    for r in csv.DictReader(open(run / "gold_scores.csv")):
        rows[r["case_id"]] = {k: (1 if v == "True" else 0 if v == "False" else float(v))
                              for k, v in r.items() if k != "case_id"}
    for line in open(run / "predictions.jsonl"):
        p = json.loads(line)
        cid = str(p["case_id"])
        card = p.get("final_card") or p.get("card") or ""
        hard = hard_violations(check_card(card, notes[cid]))
        rows[cid]["rules"] = len(hard)
        rows[cid]["any_rule"] = 1 if hard else 0
    return rows


def stat(rows, ids, num, den, kind):
    s = sum(rows[i][num] for i in ids)
    if kind == "sum":
        return s
    if kind == "mean":
        return s / len(ids)
    if kind == "pctN":
        return 100 * s / len(ids)
    d = sum(rows[i][den] for i in ids)
    return 100 * s / d if d else float("nan")


def paired(a, b, ids, n=5000, seed=0):
    random.seed(seed)
    boots = [[random.choice(ids) for _ in ids] for _ in range(n)]
    out = {}
    for label, num, den, kind in MEASURES:
        d0 = stat(b, ids, num, den, kind) - stat(a, ids, num, den, kind)
        ds = sorted(stat(b, s, num, den, kind) - stat(a, s, num, den, kind) for s in boots)
        out[label] = (d0, ds[int(0.025 * n)], ds[int(0.975 * n) - 1])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path, help="pairs of run folders: A1 B1 [A2 B2 ...]; prints B minus A")
    ap.add_argument("--split", default="test")
    ap.add_argument("--cases", type=Path, default=None)
    ap.add_argument("--resamples", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if len(a.runs) % 2:
        sys.exit("give runs in pairs: A B [A B ...]")
    cases = a.cases or ROOT / "data_pipeline" / a.split / f"{a.split}_cases.jsonl"
    notes = load_notes(cases)
    for ra, rb in zip(a.runs[::2], a.runs[1::2]):
        A, B = load_run(ra, notes), load_run(rb, notes)
        ids = sorted(set(A) & set(B))
        print(f"\n{rb.name} minus {ra.name}  ({len(ids)} cases, 95% interval over {a.resamples} resamples, seed {a.seed})")
        for label, (d, lo, hi) in paired(A, B, ids, a.resamples, a.seed).items():
            star = " *" if lo > 0 or hi < 0 else ""
            print(f"  {label:44s} {d:+7.2f}  [{lo:+.2f}, {hi:+.2f}]{star}")


if __name__ == "__main__":
    main()
