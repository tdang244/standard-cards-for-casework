#!/usr/bin/env python3
"""Run the pattern sweep and the duplicate-loop merge on the test labels, the same as train and dev.

Test labels live inside test/resolved/<case>.json (with the flags make_sheets.py uses to pick the rows people
check), not as plain label files, so:

    python test_sweep_io.py seed     # test/resolved/*.json "label" -> test/labels/<case>.json (plain labels)
    python sweep_opus.py --split test --round 1 && python sweep_opus.py --split test --round 1 --apply   # rounds 1-3
    python merge_dup_loops.py --split test && python merge_dup_loops.py --split test --apply
    python test_sweep_io.py sync     # swept labels -> test/resolved/ (originals kept in test/resolved_pre_sweep/)
    python make_sheets.py --split test --prefill --double-cases 54 56 78 108 --budget 40 30 20 15

`sync` also flags what the sweep changed, so the people checking the sheets see it: a note whose spans changed
gets a note flag, and a loop that was added or changed gets a loop flag (both carry the sweep's reason). Flags of
loops the sweep removed are dropped. These rows then count as unsettled when make_sheets.py samples rows.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil

from common import DATA_PIPELINE

RES, PRE, LAB = DATA_PIPELINE / "test" / "resolved", DATA_PIPELINE / "test" / "resolved_pre_sweep", DATA_PIPELINE / "test" / "labels"


def reasons(case_id: str) -> tuple[dict, dict]:
    """{note_idx: [reason]}, {loop_id or item: [reason]} from the sweep and merge logs."""
    by_note, by_loop = {}, {}
    for log in sorted((DATA_PIPELINE / "test").glob("sweep*_log.md")) + [DATA_PIPELINE / "test" / "merge_dup_log.md"]:
        if not log.exists():
            continue
        txt = log.read_text()
        m = re.search(rf"^## {re.escape(case_id)}\n(.*?)(?=^## |\Z)", txt, re.S | re.M)
        if not m:
            continue
        for entry in re.split(r"\n(?=- )", m.group(1)):
            if not entry.startswith("- ") or entry.startswith("- ~~"):
                continue  # struck-through entries were rejected and not applied
            head = entry.splitlines()[0][2:]
            why = f"{'pattern sweep' if 'sweep' in log.name else 'duplicate merge'}: {head.split(': ', 1)[-1][:300]}"
            for n in set(re.findall(r'"(?:note_idx|opened_note)": (\d+)', entry)):
                by_note.setdefault(n, []).append(why)
            for lid in re.findall(r"\bL\d+\b", head):
                by_loop.setdefault(lid, []).append(why)
    return by_note, by_loop


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["seed", "sync"])
    a = ap.parse_args()
    if a.step == "seed":
        LAB.mkdir(exist_ok=True)
        for p in sorted(RES.glob("*.json")):
            r = json.loads(p.read_text())
            if not (LAB / p.name).exists():
                (LAB / p.name).write_text(json.dumps({**r["label"], "source": "opus tie-break"}, indent=1, ensure_ascii=False))
        print(f"seeded {len(list(LAB.glob('*.json')))} test label files from test/resolved")
        return

    PRE.mkdir(exist_ok=True)
    n_notes = n_loops = 0
    for p in sorted(LAB.glob("*.json")):
        if not (PRE / p.name).exists():
            shutil.copy2(RES / p.name, PRE / p.name)
        r = json.loads((PRE / p.name).read_text())
        old, new = r["label"], json.loads(p.read_text())
        by_note, by_loop = reasons(p.stem)
        key = lambda s: (s["note_idx"], s["quote"], s["cue"], s["strength"])
        os_, ns_ = {key(s) for s in old["spans"]}, {key(s) for s in new["spans"]}
        changed_notes = {k[0] for k in os_ ^ ns_}
        # the sweep renumbers loop ids, so loops are matched by where they open (note + quote), not by id
        lkey = lambda lp: (lp["opened_note"], lp["opened_quote"])
        oldl = {lkey(lp): lp for lp in old["loops"]}
        nf = {k: list(v) for k, v in r["note_flags"].items()}
        for n in sorted(changed_notes):
            nf.setdefault(str(n), []).append(" | ".join(by_note.get(str(n), [])) or "pattern sweep changed a label in this note")
        strip = lambda lp: {k: v for k, v in lp.items() if k != "loop_id"}
        lf = {}
        for lp in new["loops"]:
            before = oldl.get(lkey(lp))
            if before is not None and before["loop_id"] in r["loop_flags"]:
                lf[lp["loop_id"]] = list(r["loop_flags"][before["loop_id"]])  # the tie-breaker's flag moves with its loop
            if before is None or json.dumps(strip(before), sort_keys=True) != json.dumps(strip(lp), sort_keys=True):
                what = "added" if before is None else "changed (events or wording)"
                why = [w for n in {str(lp["opened_note"])} for w in by_note.get(n, [])]
                lf.setdefault(lp["loop_id"], []).append(" | ".join(dict.fromkeys(why)) or f"loop {what} by the pattern sweep; check it")
                n_loops += 1
        n_notes += len(changed_notes)
        label = {k: new[k] for k in ("unit_id", "client", "spans", "loops") if k in new}
        stats = dict(r.get("stats", {}), sweep_notes_flagged=len(changed_notes))
        (RES / p.name).write_text(json.dumps({**r, "label": label, "note_flags": nf, "loop_flags": lf, "stats": stats},
                                             indent=1, ensure_ascii=False))
    print(f"synced {len(list(LAB.glob('*.json')))} cases into test/resolved; flagged {n_notes} notes and {n_loops} loops "
          f"changed by the sweep (originals in test/resolved_pre_sweep)")


if __name__ == "__main__":
    main()
