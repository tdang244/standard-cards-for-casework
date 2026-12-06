#!/usr/bin/env python3
"""Validate filled dev/test sheets (one annotator's notes + loops sheet). Run until it prints OK.

    python check_sheets.py --split test --annotator A1

Checks: every row a person has to check (check = yes or sample; every row if the sheet has no check column) is marked reviewed = yes; strengths are clear/borderline; each quote is copied exactly from its note
and under 20 words; quotes and strengths line up; a Cue 3 span has a missed contact at or before it in the case;
loops open in a case note that is not the last one (terminal-note rule); events come after the opening, inside the
case, with valid stage and link, and exact quotes.
"""

from __future__ import annotations

import argparse
import sys

from common import CUES, LINKS, LOOP_TYPES, STAGES, STRENGTHS, DATA_PIPELINE, norm, quote_in
from rule_checker import NO_CONTACT, TEMPLATE_LINE
from sheets import read_csv


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--annotator", required=True)
    a = ap.parse_args()
    sheets = DATA_PIPELINE / a.split / "sheets"
    nrows = read_csv(sheets / f"{a.split}_notes_{a.annotator}.csv")
    lrows = read_csv(sheets / f"{a.split}_loops_{a.annotator}.csv")
    errs = []
    text = {(r["case_id"], int(r["note_idx"])): norm(r["note_text"]) for r in nrows}
    case_notes: dict[str, list[int]] = {}
    for r in nrows:
        case_notes.setdefault(r["case_id"], []).append(int(r["note_idx"]))
    for r in nrows:
        where = f"notes case {r['case_id']} note {r['note_idx']}"
        if r.get("check", "yes") in ("yes", "sample") and r["reviewed"].strip().lower() != "yes":
            errs.append(f"{where}: check is '{r.get('check', 'yes')}' but reviewed is not 'yes'")
        n = int(r["note_idx"])
        for c in CUES:
            qs = [q.strip() for q in r[f"cue{c}_quote"].split("||") if q.strip()]
            st = [s.strip() for s in r[f"cue{c}_strength"].split("||") if s.strip()]
            if bool(qs) != bool(st) or (len(st) not in (1, len(qs)) and qs):
                errs.append(f"{where} cue {c}: {len(qs)} quotes but {len(st)} strengths")
            for s in st:
                if s not in STRENGTHS:
                    errs.append(f"{where} cue {c}: strength '{s}' (use clear or borderline; leave blank for none)")
            for q in qs:
                if not quote_in(q, r["note_text"]):
                    errs.append(f"{where} cue {c}: quote not copied exactly: \"{q[:60]}\"")
                if len(q.split()) >= 20:
                    errs.append(f"{where} cue {c}: quote has {len(q.split())} words (keep under 20)")
            if c == 3 and qs:
                earlier = [i for i in case_notes[r["case_id"]] if i <= n
                           and NO_CONTACT.search(TEMPLATE_LINE.sub("", text[(r["case_id"], i)]))]
                if not earlier:
                    errs.append(f"{where} cue 3: no missed contact at or before this note in the case")
    opened = {}
    for r in lrows:
        where = f"loops case {r['case_id']} {r['loop_id']} ({r['row']})"
        if r.get("check", "yes") in ("yes", "sample") and r.get("reviewed", "").strip().lower() != "yes":
            errs.append(f"{where}: check is '{r.get('check', 'yes')}' but reviewed is not 'yes'")
        cid, idxs = r["case_id"], case_notes.get(r["case_id"])
        if idxs is None:
            errs.append(f"{where}: case not in the notes sheet")
            continue
        try:
            n = int(r["note_idx"])
        except ValueError:
            errs.append(f"{where}: note_idx '{r['note_idx']}'")
            continue
        if n not in idxs:
            errs.append(f"{where}: note {n} is not in this case")
            continue
        if not quote_in(r["quote"], text[(cid, n)]):
            errs.append(f"{where}: quote not copied exactly: \"{r['quote'][:60]}\"")
        if r["row"] == "open":
            opened[(cid, r["loop_id"])] = n
            if n == max(idxs):
                errs.append(f"{where}: opened in the last note (terminal-note rule)")
            if r["type"] not in LOOP_TYPES:
                errs.append(f"{where}: type '{r['type']}'")
            for f in ("item", "recorded", "unknown"):
                if not r[f].strip():
                    errs.append(f"{where}: {f} is empty")
        elif r["row"] == "event":
            o = opened.get((cid, r["loop_id"]))
            if o is None:
                errs.append(f"{where}: event before (or without) its 'open' row")
            elif n <= o:
                errs.append(f"{where}: event note {n} is not after the opening note {o}")
            if r["stage"] not in STAGES or r["link"] not in LINKS:
                errs.append(f"{where}: stage '{r['stage']}' / link '{r['link']}'")
        else:
            errs.append(f"{where}: row must be 'open' or 'event'")
    for e in errs:
        print(e)
    print("OK" if not errs else f"{len(errs)} problems")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
