#!/usr/bin/env python3
"""Turn the extract model's item lists into cards (Mac, after the eval job), so the usual scorers work unchanged.

    python extract_to_cards.py ../../Qwen3-8B/lora_extract/results/eval-<id>/extract [--split dev]

Reads <run>/predictions.jsonl (run_baseline.py output: the item list is in "raw_output"), parses each list with
extract_format.parse, writes the card with render_card.render (card style 2, as for v2) and saves
<run>/../extract_cards/predictions.jsonl (extract_cards_style1/ with --style 1, the style of the dev answer key) with "card" / "final_card" replaced by that card (the list stays in
"item_list"). Also writes <run>/../extract_cards/parse_report.md: lines that did not parse, quotes not found in the
note, and how many crisis items each list has against the dev labels.

Then score as usual:
    cd ../../Qwen3-8B/baseline && python3 summarize_rules.py ../lora_extract/results/eval-<id>/extract_cards --cases ../../data_pipeline/dev/dev_cases.jsonl
    python3 score_vs_gold.py ../../Qwen3-8B/lora_extract/results/eval-<id>/extract_cards ../../Qwen3-8B/lora_v2/results/eval-3590751/tuned ...
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import sys
from pathlib import Path

from common import DATA_PIPELINE, MODELS, read_jsonl, write_jsonl
from derive_case import derive
from extract_format import parse
from missed_contact import load as load_missed
from render_card import render

sys.path.insert(0, str(MODELS / "baseline"))
from card_parser import parse_card, strip_think  # noqa: E402
from rule_checker import check_card  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path, help="folder with the extract model's predictions.jsonl")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--style", type=int, choices=[1, 2], default=2, help="card style: 2 as for v2 (default); 1 as the dev answer key")
    a = ap.parse_args()
    out = a.out or a.run.parent / ("extract_cards" if a.style == 2 else f"extract_cards_style{a.style}")
    cases = {c["case_id"]: c for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl")}
    rows, report = [], []
    tot = {"bad_lines": 0, "outside_case": 0, "quote_not_found": 0, "unknown_type": 0, "no_missed_line": 0,
           "crisis_pred": 0, "crisis_gold": 0, "hard": 0, "hit_max": 0}
    for r in read_jsonl(a.run / "predictions.jsonl"):
        case = cases[str(r["case_id"])]
        notes = {n["note_idx"]: " ".join(n["text"].split()) for n in case["notes"]}
        idxs = sorted(notes)
        text = strip_think(r.get("raw_output") or r.get("card") or "")
        pcase, info = parse(text, notes, idxs, str(r["case_id"]), case["client"])
        card, rinfo = render(pcase, notes, a.style)
        gold = json.loads((DATA_PIPELINE / a.split / "gold" / f"{case['case_id']}.json").read_text())
        mc = load_missed(a.split, case["client"])
        gcase = derive(gold, idxs, notes, str(r["case_id"]), sorted(mc) if mc is not None else None)
        g_crisis = sum(lp["type"] == "crisis_response" for lp in gcase["loops"])
        viol = check_card(card, notes)
        new = dict(r, item_list=text, card=card, final_card=card, final_source="extract+render", retried=False,
                   parsed=parse_card(card, notes), violations_raw=viol, extract_parse=info, render=rinfo)
        rows.append(new)
        for k in ("bad_lines", "outside_case", "quote_not_found", "unknown_type"):
            tot[k] += info[k]
        tot["no_missed_line"] += not info["missed_line"]
        tot["crisis_pred"] += info["n_crisis"]
        tot["crisis_gold"] += g_crisis
        tot["hard"] += bool(rinfo["hard_violations"])
        tot["hit_max"] += bool(r.get("hit_max_new_tokens"))
        report.append(f"| {r['case_id']} | {info['n_spans']} / {len(gcase['spans'])} | {info['n_loops']} / {len(gcase['loops'])} "
                      f"| {info['n_crisis']} / {g_crisis} | {info['quote_not_found']} | {info['bad_lines']} | "
                      f"{rinfo['n_seen']} | {rinfo['n_cant_tell']} | {', '.join(rinfo['hard_violations']) or '-'} |")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "predictions.jsonl", rows)
    md = [f"# Item lists -> cards: {a.run}", "",
          f"{len(rows)} cases. Lines that did not parse: {tot['bad_lines']}; citing a note outside the case: "
          f"{tot['outside_case']}; quotes not found in the note: {tot['quote_not_found']}; unknown item type: "
          f"{tot['unknown_type']}; no 'Missed contacts' line: {tot['no_missed_line']}; output cut at the token limit: "
          f"{tot['hit_max']}; cards still breaking a hard rule after rendering: {tot['hard']}.",
          f"Crisis items listed: {tot['crisis_pred']} ({a.split} labels: {tot['crisis_gold']}).", "",
          "| case | evidence (model / labels) | items | crisis items | quotes not found | bad lines | Seen lines | Can't tell lines | hard rules |",
          "|---|---|---|---|---|---|---|---|---|"] + report
    (out / "parse_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:4]))
    print(f"wrote {out}/predictions.jsonl and parse_report.md")


if __name__ == "__main__":
    main()
