#!/usr/bin/env python3
"""Write the dev and test annotation sheets, pre-filled from the reviewed labels (Sonnet draft, then an Opus review).

    python make_sheets.py --split test --prefill --double-cases 54 56 78 108   # after adjudicate_opus.py --build
    python make_sheets.py --split dev  --prefill
    python make_sheets.py --split test --prefill --source merged    # Sonnet only (before the Opus review existed)

Assignment is the same as v1 (`v1/test_set/sheets/assignment.json`) plus the cases added by extend_splits.py
(splits.json "extension"). On double-annotated test cases A1 gets the pre-filled label and **A2 gets a blank sheet**
(the anchoring check).

The `check` column says which rows a person must look at (triage):
  - `yes`: Opus changed, added or removed something on this note or loop (why_check says what and why), a label
    failed an automatic check, or the sheet is blank;
  - `sample`: the two models agree, and the row was drawn at random (--sample-share) so triage_report.py can
    measure how often agreed rows are wrong;
  - empty: the models agree; accepted without a check.
Planted errors (about --plant-share, key in <split>/keys/planted.json, not for annotators) go only into `yes` and
`sample` rows, so they measure how carefully checked rows are read.

Writes <split>/sheets/<split>_notes_<ann>.csv, <split>_loops_<ann>.csv and assignment.json. It refuses to
overwrite sheets once annotation has started (any `reviewed` or `comment` cell filled) unless --force.
"""

from __future__ import annotations

import argparse
import json
import random

import csv

from common import CUES, SPLITS, V1, DATA_PIPELINE, read_jsonl
from sheets import LOOP_COLS, NOTE_COLS, loop_rows, note_rows, write_csv


def annotation_started(path) -> bool:
    """True if anyone has filled a `reviewed` or `comment` cell in an existing sheet."""
    if not path.exists():
        return False
    with open(path, newline="", encoding="utf-8") as f:
        return any((r.get("reviewed") or "").strip() or (r.get("comment") or "").strip() for r in csv.DictReader(f))


def sampled(split: str, cid: str, what: str, share: float) -> bool:
    """A fixed random draw per row, so re-running gives the same sample."""
    return random.Random(f"sample-{split}-{cid}-{what}").random() < share


def plant(label: dict, rng: random.Random, share: float, span_ok=lambda s: True, loop_ok=lambda lp: True) -> tuple[dict, list[dict]]:
    """Move some quotes to a wrong cue, make some unclear links explicit, turn some mentions into outcomes
    (only in spans and loops that pass span_ok / loop_ok, i.e. rows a person will read)."""
    label = json.loads(json.dumps(label))
    planted = []
    for s in label["spans"]:
        if span_ok(s) and rng.random() < share:
            old = s["cue"]
            s["cue"] = rng.choice([c for c in CUES if c not in (old, 3)])
            planted.append({"kind": "span", "note_idx": s["note_idx"], "quote": s["quote"], "change": f"cue {old} -> {s['cue']}"})
    for lp in label["loops"]:
        if not loop_ok(lp):
            continue
        for e in lp["events"]:
            if rng.random() < share * 2:  # events are fewer than spans
                if e["link"] == "unclear":
                    e["link"] = "explicit"
                    what = "link unclear -> explicit"
                elif e["stage"] != "outcome":
                    what = f"stage {e['stage']} -> outcome"
                    e["stage"] = "outcome"
                else:
                    continue
                planted.append({"kind": "event", "loop": lp["item"], "note_idx": e["note_idx"], "change": what})
    return label, planted


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--prefill", action="store_true", help="pre-fill from <split>/merged (otherwise blank sheets)")
    ap.add_argument("--plant-share", type=float, default=0.05)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--force", action="store_true", help="overwrite sheets even if annotation has started")
    ap.add_argument("--source", choices=["resolved", "reviewed", "merged"], default="resolved",
                    help="resolved = after the Opus tie-breaker (adjudicate_opus.py); reviewed = Opus review only; merged = Sonnet only")
    ap.add_argument("--double-cases", nargs="+", default=None,
                    help="test cases that get a second, blank sheet (default: all double cases from v1 and the extension)")
    ap.add_argument("--sample-share", type=float, default=0.2, help="share of agreed rows drawn for a check")
    ap.add_argument("--budget", type=int, nargs=4, default=None, metavar=("OPEN_NOTES", "SETTLED_NOTES", "OPEN_LOOPS", "SETTLED_LOOPS"),
                    help="check only this many rows, drawn at random per group (unsettled / settled); all other rows are "
                         "accepted as pre-filled. triage_report.py weights the groups by their size")
    a = ap.parse_args()
    rng = random.Random(f"{a.seed}-{a.split}-plants")
    cases = read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl")
    v1_assign = json.loads((V1 / "test_set" / "sheets" / "assignment.json").read_text())
    owners = dict(v1_assign[a.split]["cases"])
    double = set(v1_assign[a.split]["double_cases"])
    ext = json.loads(SPLITS.read_text()).get("extension", {})  # cases added by extend_splits.py
    for cid, anns in ext.get("owners", {}).items():
        if any(c["case_id"] == cid for c in cases):
            owners[cid] = anns
    double |= {cid for cid in ext.get("double_cases", []) if cid in owners}
    if a.double_cases is not None:  # fewer blank sheets: the other formerly double cases keep only their first annotator
        assert set(a.double_cases) <= double, f"not double cases: {sorted(set(a.double_cases) - double)}"
        for cid in double - set(a.double_cases):
            owners[cid] = owners[cid][:1]
        double = set(a.double_cases)
    annotators = v1_assign["annotators"]
    notes_out = {x: [] for x in annotators}
    loops_out = {x: [] for x in annotators}
    key = {}
    missing = []
    budget = a.budget is not None
    strata = {}
    if budget:  # a fixed number of rows to check, drawn at random from the unsettled and the settled rows
        pools = {"notes_open": [], "notes_settled": [], "loops_open": [], "loops_settled": []}
        for case in cases:
            f = json.loads((DATA_PIPELINE / a.split / a.source / f"{case['case_id']}.json").read_text())
            for n in case["notes"]:
                pools["notes_open" if str(n["note_idx"]) in f["note_flags"] else "notes_settled"].append((case["case_id"], n["note_idx"]))
            for lp in f["label"]["loops"]:
                pools["loops_open" if lp["loop_id"] in f["loop_flags"] else "loops_settled"].append((case["case_id"], lp["loop_id"]))
        brng = random.Random(f"budget-{a.split}-{a.seed}")
        chosen_rows = {}
        for (name, pool), k in zip(pools.items(), a.budget):
            pick = brng.sample(pool, min(k, len(pool)))
            chosen_rows[name] = set(pick)
            strata[name] = {"population": len(pool), "checked": len(pick)}
    for case in cases:
        cid = case["case_id"]
        label, flags = None, {"note_flags": {}, "loop_flags": {}}
        if a.prefill:
            if a.source in ("resolved", "reviewed"):
                p = DATA_PIPELINE / a.split / a.source / f"{cid}.json"
                if p.exists():
                    flags = json.loads(p.read_text())
                    base = flags["label"]
            else:
                p = DATA_PIPELINE / a.split / "merged" / f"{cid}.json"
                if p.exists():
                    base = json.loads(p.read_text())["label"]
            if not p.exists():
                missing.append(cid)
                continue
        nf, lf = flags["note_flags"], flags["loop_flags"]
        if budget:
            note_check = {n["note_idx"]: ("yes" if (cid, n["note_idx"]) in chosen_rows["notes_open"] else
                                          "sample" if (cid, n["note_idx"]) in chosen_rows["notes_settled"] else "")
                          for n in case["notes"]}
            loop_check = {lp["loop_id"]: ("yes" if (cid, lp["loop_id"]) in chosen_rows["loops_open"] else
                                          "sample" if (cid, lp["loop_id"]) in chosen_rows["loops_settled"] else "")
                          for lp in base["loops"]}
        else:
            note_check = {n["note_idx"]: ("yes" if str(n["note_idx"]) in nf else
                                          "sample" if sampled(a.split, cid, f"n{n['note_idx']}", a.sample_share) else "")
                          for n in case["notes"]}
        if a.prefill and not budget:
            loop_check = {lp["loop_id"]: ("yes" if lp["loop_id"] in lf else
                                          "sample" if sampled(a.split, cid, lp["loop_id"], a.sample_share) else "")
                          for lp in base["loops"]}
        if a.prefill:
            label, planted = plant(base, rng, a.plant_share, lambda s: note_check[s["note_idx"]] != "",
                                   lambda lp: loop_check[lp["loop_id"]] != "")
            key[cid] = planted
        for ann in owners[cid]:
            blank = cid in double and ann == annotators[1]
            nrows = note_rows(case, None if blank else label)
            lrows = loop_rows(cid, None if blank else label)
            for r in nrows:
                if blank or not a.prefill:
                    r["check"], r["why_check"] = "yes", "blank sheet: label this note from the notes alone"
                else:
                    r["check"] = note_check[r["note_idx"]]
                    r["why_check"] = (" | ".join(nf.get(str(r["note_idx"]), [])) if r["check"] else "") or (
                        "random check of a row the models settled" if r["check"] == "sample" else "")
            for r in lrows:
                r["check"] = loop_check[r["loop_id"]]
                r["why_check"] = ((" | ".join(lf.get(r["loop_id"], [])) if r["check"] else "") or
                                  ("random check of a loop the models settled" if r["check"] == "sample" else "")) if r["row"] == "open" else ""
            notes_out[ann] += nrows
            loops_out[ann] += lrows
    if missing:
        raise SystemExit(f"no merged draft for cases {missing}: run draft_labels.py and merge_drafts.py first")
    sheets = DATA_PIPELINE / a.split / "sheets"
    if not a.force:
        for ann in annotators:
            for name in (f"{a.split}_notes_{ann}.csv", f"{a.split}_loops_{ann}.csv"):
                if annotation_started(sheets / name):
                    raise SystemExit(f"{name}: annotation has started (reviewed/comment cells filled); nothing written. "
                                     "Use --force to overwrite.")
    for ann in annotators:
        write_csv(sheets / f"{a.split}_notes_{ann}.csv", NOTE_COLS, notes_out[ann])
        write_csv(sheets / f"{a.split}_loops_{ann}.csv", LOOP_COLS, loops_out[ann])
        print(f"{a.split} {ann}: {len({r['case_id'] for r in notes_out[ann]})} cases, {len(notes_out[ann])} notes, "
              f"{sum(r['row'] == 'open' for r in loops_out[ann])} loops pre-filled; rows to check: notes "
              f"{sum(r['check'] == 'yes' for r in notes_out[ann])} must + {sum(r['check'] == 'sample' for r in notes_out[ann])} sample, "
              f"loops {sum(r['check'] == 'yes' for r in loops_out[ann] if r['row'] == 'open')} must + "
              f"{sum(r['check'] == 'sample' for r in loops_out[ann] if r['row'] == 'open')} sample")
    (sheets / "assignment.json").write_text(json.dumps({
        "annotators": annotators, "cases": owners, "double_cases": sorted(double),
        "blank_for": {cid: annotators[1] for cid in sorted(double)}, "prefilled": a.prefill,
        "source": a.source if a.prefill else None, "sample_share": None if budget else a.sample_share,
        "budget_strata": strata or None}, indent=1) + "\n")
    if a.prefill:
        (DATA_PIPELINE / a.split / "keys").mkdir(exist_ok=True)
        (DATA_PIPELINE / a.split / "keys" / "planted.json").write_text(json.dumps(key, indent=1) + "\n")
        for ann in annotators:  # the sheets exactly as handed out, for triage_report.py
            write_csv(DATA_PIPELINE / a.split / "keys" / f"prefill_{a.split}_notes_{ann}.csv", NOTE_COLS, notes_out[ann])
            write_csv(DATA_PIPELINE / a.split / "keys" / f"prefill_{a.split}_loops_{ann}.csv", LOOP_COLS, loops_out[ann])
        print(f"planted {sum(map(len, key.values()))} errors (key in {a.split}/keys/planted.json)")


if __name__ == "__main__":
    main()
