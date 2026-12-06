#!/usr/bin/env python3
"""How many of the teammate's concrete findings on clients 83 and 102 are fixed in the current labels and cards.

    python sweep_check.py            # reads train/labels/, train/missed_contact/, train/train.jsonl

Expectations are in train/teammate_comments/known_issues.json. Her examples are also in the sweep prompt
(sweep_patterns.md), so this checks that the fixes landed, not how well the sweep generalises; for that, see the
random sample of sweep changes on other clients (sweep_sample.csv).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import json
import sys

from common import TRAIN, read_jsonl
from missed_contact import load as load_missed


def passes(x: dict, lab: dict, cards: list[dict], missed: dict) -> bool:
    n, k = x.get("note"), x["check"]
    has = lambda s, w: w is None or w.lower() in s.lower()
    if k in ("span", "no_span"):
        hit = any(s["note_idx"] == n and s["cue"] == x["cue"] and has(s["quote"], x.get("quote_has")) for s in lab["spans"])
        return hit if k == "span" else not hit
    if k == "loop_type":
        return any(lp["opened_note"] == n and lp["type"] == x["type"] for lp in lab["loops"])
    if k == "loop_item":
        return any(lp["opened_note"] == n and (has(lp["item"], x["item_has"]) or has(lp["opened_quote"], x["item_has"]))
                   for lp in lab["loops"])
    if k in ("event", "no_event"):
        hit = any(has(lp["item"], x["loop_item_has"]) and any(e["note_idx"] == n and e["link"] == x["link"] for e in lp["events"])
                  for lp in lab["loops"])
        return hit if k == "event" else not hit
    if k == "not_missed":
        return n not in missed
    mine = [c for c in cards if n is None or (n in c["note_idxs"] and n != c["note_idxs"][-1])]
    if k == "card_window":
        return all(x["must_not"] not in c["card"] for c in mine)
    if k == "card_any":
        return any(x["must"] in c["card"] for c in mine)
    if k == "no_card_text":
        return all(x["must_not"] not in c["card"] for c in mine)
    raise ValueError(k)


def main() -> None:
    issues = json.loads((TRAIN / "teammate_comments" / "known_issues.json").read_text())
    cards = read_jsonl(TRAIN / "train.jsonl")
    fixed = 0
    for x in issues:
        c = x["client"]
        lab = json.loads((TRAIN / "labels" / f"{c}.json").read_text())
        good = passes(x, lab, [r for r in cards if r["client"] == c], load_missed("train", c) or {})
        fixed += good
        print(("fixed  " if good else "OPEN   ") + f"{x['id']}: {x['comment']}")
    print(f"{fixed} of {len(issues)} findings fixed ({fixed / len(issues):.0%})")
    sys.exit(0 if fixed / len(issues) >= 0.8 else 1)


if __name__ == "__main__":
    main()
