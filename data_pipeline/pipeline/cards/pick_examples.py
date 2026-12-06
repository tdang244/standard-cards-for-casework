#!/usr/bin/env python3
"""Propose worked examples for the team to choose from (plan section 3a): long training cases that show
(a) a link not established, (b) a later note that settles something uncertain earlier, and
(c) planned -> done -> outcome not written.

    python pick_examples.py              # from the audited labels in train/labels/
    python pick_examples.py --provisional --n 5

Writes train/example_candidates.md with the notes and the rendered card for each candidate. Nothing goes into a
prompt from here: you and your teammate pick and edit, then the chosen cards go into make_examples.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json

from common import TRAIN, load_notes, notes_block
from derive_case import derive, windows
from render_card import render


def features(case: dict) -> dict:
    loops = case["loops"]
    return {
        "link_not_established": sum(lp["state"] == "ambiguous" for lp in loops),
        "later_note_settles": sum(lp["state"] == "closed" and len(lp["events"]) >= 2 for lp in loops),
        "done_outcome_unknown": sum(lp["state"] != "closed" and any(e["stage"] == "done" for e in lp["events"]) for lp in loops),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provisional", action="store_true")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--min-notes", type=int, default=10)
    a = ap.parse_args()
    notes_all = load_notes()
    if a.provisional:
        labels = [json.loads(p.read_text())["label"] for p in sorted((TRAIN / "merged").glob("*.json"))]
    else:
        labels = [json.loads(p.read_text()) for p in sorted((TRAIN / "labels").glob("*.json"))]
    cands = []
    for lab in labels:
        notes = notes_all[lab["client"]]
        for k, idxs in enumerate(windows(sorted(notes))):
            if len(idxs) < a.min_notes:
                continue
            case = derive(lab, idxs, notes, f"{lab['client']}w{k}")
            f = features(case)
            card, info = render(case, notes)
            if info["hard_violations"]:
                continue
            score = (sum(v > 0 for v in f.values()), sum(f.values()))
            cands.append((score, case, f, card))
    cands.sort(key=lambda t: t[0], reverse=True)
    picked, used = [], set()
    for score, case, f, card in cands:  # one window per client
        if case["client"] in used:
            continue
        used.add(case["client"])
        picked.append((case, f, card))
        if len(picked) == a.n:
            break
    out = ["# Example candidates (for the team to choose from)", "",
           "Long training cases ranked by how many of these they show: (a) link not established, (b) a later note "
           "settles something uncertain earlier, (c) done but outcome not written. Pick and edit 3; nothing here is in a prompt.", ""]
    for case, f, card in picked:
        out += [f"## Case {case['case_id']} (client {case['client']}, notes {case['note_idxs'][0]}-{case['note_idxs'][-1]})",
                f"(a) {f['link_not_established']}, (b) {f['later_note_settles']}, (c) {f['done_outcome_unknown']}", "",
                "Notes:", "```", notes_block(notes_all[case["client"]], case["note_idxs"]), "```", "", "Card:", "```", card, "```", ""]
    (TRAIN / "example_candidates.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote train/example_candidates.md: {len(picked)} candidates from {len(cands)} windows")


if __name__ == "__main__":
    main()
