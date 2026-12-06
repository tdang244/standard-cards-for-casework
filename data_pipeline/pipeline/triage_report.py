#!/usr/bin/env python3
"""How much did people change, by triage group? The number to report for the rows nobody checked.

    python triage_report.py --split test

Compares each filled sheet with the copy handed out (<split>/keys/prefill_*.csv). For rows with check = yes, sample
and (if anyone edited them anyway) empty, it counts rows whose labels were changed. Rows holding a planted error are
counted apart: changing them is a catch. The changed share among `sample` rows (the two models agreed, drawn at
random) estimates the error rate of the agreed rows that were accepted without a check; it is printed with a 95%
Wilson interval.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter

from common import CUES, DATA_PIPELINE, norm
from sheets import read_csv

NOTE_FIELDS = [f"cue{c}_{f}" for c in CUES for f in ("strength", "quote")]
LOOP_FIELDS = ["row", "note_idx", "quote", "item", "type", "stage", "link"]


def wilson(k: int, n: int) -> str:
    if n == 0:
        return "n/a"
    p, z = k / n, 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * p:.0f}% (95% CI {100 * max(0, c - h):.0f}-{100 * min(1, c + h):.0f}%)"


def cells(r: dict, fields: list[str]) -> tuple:
    return tuple(norm(r.get(f, "") or "") for f in fields)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    a = ap.parse_args()
    sheets, keys = DATA_PIPELINE / a.split / "sheets", DATA_PIPELINE / a.split / "keys"
    assign = json.loads((sheets / "assignment.json").read_text())
    planted = json.loads((keys / "planted.json").read_text())
    plant_notes = {(cid, p["note_idx"]) for cid, ps in planted.items() for p in ps if p["kind"] == "span"}
    plant_events = {(cid, p["note_idx"]) for cid, ps in planted.items() for p in ps if p["kind"] == "event"}
    pooled = Counter()
    for ann in assign["annotators"]:
        given_n, given_l = keys / f"prefill_{a.split}_notes_{ann}.csv", keys / f"prefill_{a.split}_loops_{ann}.csv"
        if not given_n.exists():
            continue
        filled_n = {(r["case_id"], int(r["note_idx"])): r for r in read_csv(sheets / f"{a.split}_notes_{ann}.csv")}
        filled_l = {}
        for r in read_csv(sheets / f"{a.split}_loops_{ann}.csv"):
            filled_l.setdefault((r["case_id"], r["loop_id"]), []).append(r)
        given_loops = {}
        for r in read_csv(given_l):
            given_loops.setdefault((r["case_id"], r["loop_id"]), []).append(r)
        cnt = Counter()
        for r in read_csv(given_n):
            k = (r["case_id"], int(r["note_idx"]))
            if r["case_id"] == "" or assign.get("blank_for", {}).get(r["case_id"]) == ann:
                continue
            g = r["check"] or "none"
            changed = k not in filled_n or cells(filled_n[k], NOTE_FIELDS) != cells(r, NOTE_FIELDS)
            if k in plant_notes:
                cnt["plant_rows"] += 1
                cnt["plant_caught"] += changed
            else:
                cnt[f"notes_{g}"] += 1
                cnt[f"notes_{g}_changed"] += changed
        for k, rows in given_loops.items():
            if assign.get("blank_for", {}).get(k[0]) == ann:
                continue
            g = rows[0]["check"] or "none"
            new = filled_l.get(k, [])
            changed = [cells(x, LOOP_FIELDS) for x in rows] != [cells(x, LOOP_FIELDS) for x in new]
            if any((k[0], int(x["note_idx"])) in plant_events for x in rows if x["row"] == "event"):
                cnt["plant_loops"] += 1
                cnt["plant_loops_caught"] += changed
            else:
                cnt[f"loops_{g}"] += 1
                cnt[f"loops_{g}_changed"] += changed
        pooled.update(cnt)
        print(f"== {a.split} {ann}")
        for unit in ("notes", "loops"):
            for g in ("yes", "sample", "none"):
                n, k = cnt[f"{unit}_{g}"], cnt[f"{unit}_{g}_changed"]
                if n:
                    print(f"  {unit} check={g:6}: {n} rows, changed {wilson(k, n)}")
        print(f"  planted errors caught: notes {cnt['plant_caught']}/{cnt['plant_rows']}, loops {cnt['plant_loops_caught']}/{cnt['plant_loops']}")
    strata = assign.get("budget_strata")
    if strata:  # fixed budget: rows checked per group were drawn at random, so weight each group by its size
        print("== whole test set (each group weighted by its size)")
        for unit in ("notes", "loops"):
            po, ps = strata[f"{unit}_open"]["population"], strata[f"{unit}_settled"]["population"]
            ro = pooled[f"{unit}_yes_changed"] / max(1, pooled[f"{unit}_yes"])
            rs = pooled[f"{unit}_sample_changed"] / max(1, pooled[f"{unit}_sample"])
            # rows a person checked are corrected; only the unchecked ones keep their error rate
            unchecked_o = po - pooled[f"{unit}_yes"]
            unchecked_s = ps - pooled[f"{unit}_sample"]
            wrong = ro * unchecked_o + rs * unchecked_s
            print(f"  {unit}: unsettled {wilson(pooled[f'{unit}_yes_changed'], pooled[f'{unit}_yes'])} of {pooled[f'{unit}_yes']} checked "
                  f"(of {po}); settled {wilson(pooled[f'{unit}_sample_changed'], pooled[f'{unit}_sample'])} of {pooled[f'{unit}_sample']} checked "
                  f"(of {ps}); estimated wrong rows left in the gold labels: {wrong:.0f} of {po + ps} ({100 * wrong / max(1, po + ps):.0f}%)")
    print("-> report these as the error rate of the test labels that no person checked")


if __name__ == "__main__":
    main()
