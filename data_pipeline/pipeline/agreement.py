#!/usr/bin/env python3
"""Agreement on the double-annotated test cases, and the anchoring check (A1 corrected a draft, A2 started blank).

    python agreement.py --split test                 # A1 vs A2; also the raw draft vs each annotator
    python agreement.py --split test --write-adjudication   # writes test/sheets/test_*_ADJ.csv for the third person

Per cue: Cohen's kappa on the note-level label (none / borderline / clear) and on presence (none vs any), and
span F1 (same note and cue, overlapping quote). Loops: F1 on matched loops (same opening note, overlapping quote or
item), and agreement of the derived state on matched loops. Flag any kappa under 0.6.
Anchoring: if draft-vs-A1 agreement is much higher than draft-vs-A2, A1 leaned on the draft.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter

from common import CUES, DATA_PIPELINE, read_jsonl
from derive_case import loop_state
from merge_drafts import overlap
from sheets import LOOP_COLS, NOTE_COLS, loop_rows, note_rows, read_csv, rows_to_labels, write_csv

LEVEL = {"none": 0, "borderline": 1, "clear": 2}


def kappa(pairs: list[tuple]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def note_level(label: dict, cue: int, note: int) -> int:
    return max([LEVEL[s["strength"]] for s in label["spans"] if s["cue"] == cue and s["note_idx"] == note], default=0)


def f1(match: int, na: int, nb: int) -> float | None:
    return None if na + nb == 0 else 2 * match / (na + nb)


def compare(x: dict[str, dict], y: dict[str, dict], cases: dict[str, list[int]], name: str) -> dict:
    res = {"name": name}
    common = [c for c in cases if c in x and c in y]
    for cue in CUES:
        lev = [(note_level(x[c], cue, n), note_level(y[c], cue, n)) for c in common for n in cases[c]]
        sx = [(c, s) for c in common for s in x[c]["spans"] if s["cue"] == cue]
        sy = [(c, s) for c in common for s in y[c]["spans"] if s["cue"] == cue]
        used, m = set(), 0
        for c, s in sx:
            j = next((j for j, (c2, t) in enumerate(sy) if j not in used and c2 == c and t["note_idx"] == s["note_idx"]
                      and overlap(s["quote"], t["quote"])), None)
            if j is not None:
                used.add(j)
                m += 1
        res[f"cue{cue}"] = {"kappa_level": kappa(lev), "kappa_presence": kappa([(a > 0, b > 0) for a, b in lev]),
                            "span_f1": f1(m, len(sx), len(sy)), "n_spans": (len(sx), len(sy))}
    lx = [(c, lp) for c in common for lp in x[c]["loops"]]
    ly = [(c, lp) for c in common for lp in y[c]["loops"]]
    used, m, same_state = set(), 0, 0
    for c, lp in lx:
        j = next((j for j, (c2, q) in enumerate(ly) if j not in used and c2 == c and q["opened_note"] == lp["opened_note"]
                  and (overlap(lp["opened_quote"], q["opened_quote"]) or overlap(lp["item"], q["item"]))), None)
        if j is not None:
            used.add(j)
            m += 1
            same_state += loop_state(lp["events"]) == loop_state(ly[j][1]["events"])
    res["loops"] = {"f1": f1(m, len(lx), len(ly)), "state_agreement": same_state / m if m else None, "n": (len(lx), len(ly))}
    return res


def show(res: dict) -> None:
    fmt = lambda v: "  n/a" if v is None else f"{v:5.2f}"
    print(f"\n== {res['name']}")
    for cue in CUES:
        r = res[f"cue{cue}"]
        flag = "  <-- under 0.6" if r["kappa_level"] is not None and r["kappa_level"] < 0.6 else ""
        print(f"  cue {cue}: kappa {fmt(r['kappa_level'])} (presence {fmt(r['kappa_presence'])}), span F1 {fmt(r['span_f1'])}, spans {r['n_spans']}{flag}")
    lo = res["loops"]
    print(f"  loops: F1 {fmt(lo['f1'])}, same state {fmt(lo['state_agreement'])}, loops {lo['n']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    ap.add_argument("--write-adjudication", action="store_true")
    a = ap.parse_args()
    sheets = DATA_PIPELINE / a.split / "sheets"
    assign = json.loads((sheets / "assignment.json").read_text())
    double = assign["double_cases"]
    a1, a2 = assign["annotators"][:2]
    cases = {c["case_id"]: [n["note_idx"] for n in c["notes"]] for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl")
             if c["case_id"] in double}
    lab = {ann: rows_to_labels(read_csv(sheets / f"{a.split}_notes_{ann}.csv"), read_csv(sheets / f"{a.split}_loops_{ann}.csv"))
           for ann in (a1, a2)}
    show(compare(lab[a1], lab[a2], cases, f"{a1} (corrected draft) vs {a2} (blank sheet), {len(cases)} cases"))
    draft = {}
    for cid in cases:
        p = DATA_PIPELINE / a.split / str(assign.get("source")) / f"{cid}.json"  # what A1's sheet was pre-filled from (before plants)
        if assign.get("source") in ("resolved", "reviewed") and p.exists():
            draft[cid] = json.loads(p.read_text())["label"]
        elif (DATA_PIPELINE / a.split / "merged" / f"{cid}.json").exists():
            draft[cid] = json.loads((DATA_PIPELINE / a.split / "merged" / f"{cid}.json").read_text())["label"]
    if draft:
        show(compare(draft, lab[a1], cases, f"draft vs {a1} (anchoring: high = few corrections)"))
        show(compare(draft, lab[a2], cases, f"draft vs {a2} (independent of the draft)"))
    if a.write_adjudication:
        full = {c["case_id"]: c for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl")}
        nr, lr = [], []
        for cid in sorted(cases):
            rows = note_rows(full[cid], lab[a1].get(cid))
            other = {r["note_idx"]: r for r in note_rows(full[cid], lab[a2].get(cid))}
            for r in rows:
                diff = [f"cue{c}" for c in CUES if r[f"cue{c}_strength"] != other[r["note_idx"]][f"cue{c}_strength"]]
                r["comment"] = (f"DISAGREE {', '.join(diff)}; {a2}: " + "; ".join(
                    f"cue{c}={other[r['note_idx']][f'cue{c}_strength'] or 'none'} \"{other[r['note_idx']][f'cue{c}_quote']}\""
                    for c in [int(d[3:]) for d in diff])) if diff else ""
            nr += rows
            lr += loop_rows(cid, lab[a1].get(cid))
            lr += [{**r, "loop_id": "b" + r["loop_id"], "comment": f"from {a2}: keep or delete"}
                   for r in loop_rows(cid, lab[a2].get(cid))]
        write_csv(sheets / f"{a.split}_notes_ADJ.csv", NOTE_COLS, nr)
        write_csv(sheets / f"{a.split}_loops_ADJ.csv", LOOP_COLS, lr)
        print(f"\nwrote {a.split}_notes_ADJ.csv and _loops_ADJ.csv (starts from {a1}; {a2}'s differences in comments)")


if __name__ == "__main__":
    main()
