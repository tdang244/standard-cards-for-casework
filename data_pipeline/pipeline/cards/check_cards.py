#!/usr/bin/env python3
"""Automatic audit of every training card: the checks no person needs to do by hand.

    python check_cards.py                          # train/train_provisional.jsonl and train/train.jsonl if present
    python check_cards.py ../train/train.jsonl

For each card: every Seen quote is an exact match in the note it cites, that note is inside the case, quotes are
under 20 words, no Can't tell line repeats a note's words as if they were missing, no line repeats a phrase
("from Note 64 from Note 64"), a "Tries again" line that says a note records a missed contact cites a note
missed_contact.py marked, and every hard rule in baseline/rule_checker.py passes. Exits 1 if any card fails.
It also prints how many Seen and Can't tell lines the cards have, and warns when one count covers over 80% of
the cards (a fixed slot count the model could learn instead of reading the notes).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re
import sys
from collections import Counter
from pathlib import Path

from common import TRAIN, load_notes, read_jsonl  # first: puts baseline/ on the import path
from card_parser import parse_card  # noqa: E402
from missed_contact import load as load_missed  # noqa: E402
from rule_checker import check_card, hard_violations

TRIES = re.compile(r"Tries again after no contact: Notes? (\d+)[^:]*records a missed contact")


def count_report(rows: list[dict]) -> list[str]:
    out = []
    for part in ("Seen", "Can't tell"):
        n = Counter()
        for r in rows:
            sec = r["card"].split(part + ":", 1)[1]
            lines = []
            for l in sec.split("\n")[1:]:
                if not l.startswith("- "):
                    break
                lines.append(l)
            n[len([l for l in lines if l != "- None"])] += 1
        top, k = n.most_common(1)[0] if n else (0, 0)
        out.append(f"{part} lines per card: " + ", ".join(f"{c}: {v}" for c, v in sorted(n.items()))
                   + (f"  WARNING: {k / len(rows):.0%} of cards have {top}" if rows and k / len(rows) > 0.8 else ""))
    return out

DOUBLED = re.compile(r"\b((?:from )?Notes? \d+(?:(?:, | and )\d+)*)\b.{0,12}\b\1\b")


def check_rows(rows: list[dict], notes_all, split: str = "train") -> tuple[Counter, list[str]]:
    stats, problems = Counter(), []
    for r in rows:
        notes = {i: notes_all[r["client"]][i] for i in r["note_idxs"]}
        mc = load_missed(split, r["client"])
        for m in TRIES.finditer(r["card"]):
            if mc is not None and int(m.group(1)) not in mc:
                problems.append(f"{r['case_id']}: Tries-again line cites Note {m.group(1)}, not marked as a missed contact")
        p = parse_card(r["card"], notes)
        stats["cards"] += 1
        for s in p["seen"]:
            stats["seen_quotes"] += 1
            if s.get("unparsed") or not s.get("quote_exact"):
                problems.append(f"{r['case_id']}: Seen quote not exact in its note: {s['raw'][:80]}")
            elif s["note"] not in notes:
                problems.append(f"{r['case_id']}: Seen cites Note {s['note']}, outside the case")
            elif len(s["quote"].split()) >= 20:
                problems.append(f"{r['case_id']}: Seen quote has 20+ words")
        for line in r["card"].splitlines():
            if DOUBLED.search(line):
                problems.append(f"{r['case_id']}: repeated phrase: {line[:90]}")
        for v in hard_violations(check_card(r["card"], notes, missed=sorted(mc) if mc is not None else None)):
            problems.append(f"{r['case_id']}: {v['code']}: {v['message'][:80]}")
    return stats, problems


def main() -> None:
    paths = [Path(x) for x in sys.argv[1:]] or [p for p in (TRAIN / "train_provisional.jsonl", TRAIN / "train.jsonl") if p.exists()]
    notes_all = load_notes()
    bad = 0
    for path in paths:
        rows = read_jsonl(path)
        stats, problems = check_rows(rows, notes_all, "dev" if path.parent.name == "dev" else "train")
        for line in count_report(rows):
            print(" ", line)
        for x in problems[:20]:
            print("  FAIL", x)
        print(f"{path.name}: {stats['cards']} cards, {stats['seen_quotes']} Seen quotes checked against the notes: "
              + ("all OK" if not problems else f"{len(problems)} problems"))
        bad += len(problems)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
