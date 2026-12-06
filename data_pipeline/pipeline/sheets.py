"""Read and write the dev/test annotation sheets (codebook v1.0 section 6) and convert them to/from labels."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from common import CUES

SEP = " || "
# check: "yes" = a person must check this row (the two models disagree, or a blank sheet); "sample" = the models agree
# and this row was drawn at random to measure their error rate; "" = the models agree, accepted without a check
NOTE_COLS = (["case_id", "client", "note_idx", "note_text", "terminal_note", "check", "why_check", "reviewed"]
             + [f"cue{c}_{f}" for c in CUES for f in ("strength", "quote")] + ["comment"])
LOOP_COLS = ["case_id", "loop_id", "row", "check", "why_check", "note_idx", "quote", "item", "type", "stage", "link",
             "recorded", "unknown", "question", "reviewed", "comment"]


def write_csv(path: Path, cols: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def note_rows(case: dict, label: dict | None) -> list[dict]:
    """One row per note; cue columns filled from `label` (None = blank sheet)."""
    by = defaultdict(list)
    for s in (label or {}).get("spans", []):
        by[(s["note_idx"], s["cue"])].append(s)
    last = case["notes"][-1]["note_idx"]
    rows = []
    for n in case["notes"]:
        r = {"case_id": case["case_id"], "client": case["client"], "note_idx": n["note_idx"], "note_text": n["text"],
             "terminal_note": "yes" if n["note_idx"] == last else ""}
        for c in CUES:
            ss = by.get((n["note_idx"], c), [])
            r[f"cue{c}_strength"] = SEP.join(s["strength"] for s in ss)
            r[f"cue{c}_quote"] = SEP.join(s["quote"] for s in ss)
        rows.append(r)
    return rows


def loop_rows(case_id: str, label: dict | None) -> list[dict]:
    rows = []
    for k, lp in enumerate((label or {}).get("loops", [])):
        lid = lp.get("loop_id") or f"L{k + 1}"
        rows.append({"case_id": case_id, "loop_id": lid, "row": "open", "note_idx": lp["opened_note"],
                     "quote": lp["opened_quote"], "item": lp["item"], "type": lp["type"], "recorded": lp["recorded"],
                     "unknown": lp["unknown"], "question": lp.get("question", "")})
        for e in lp["events"]:
            rows.append({"case_id": case_id, "loop_id": lid, "row": "event", "note_idx": e["note_idx"], "quote": e["quote"],
                         "stage": e["stage"], "link": e["link"], "recorded": e.get("recorded", "")})
    return rows


def rows_to_labels(notes_rows: list[dict], loops_rows: list[dict]) -> dict[str, dict]:
    """{case_id: label} from filled sheets (spans have no `shows`; the renderer uses its default wording)."""
    out: dict[str, dict] = defaultdict(lambda: {"spans": [], "loops": []})
    for r in notes_rows:
        lab = out[r["case_id"]]
        lab["client"] = int(r["client"])
        for c in CUES:
            qs = [q.strip() for q in r[f"cue{c}_quote"].split("||") if q.strip()]
            st = [s.strip() for s in r[f"cue{c}_strength"].split("||") if s.strip()]
            if len(st) == 1 and len(qs) > 1:
                st = st * len(qs)
            for q, s in zip(qs, st):
                lab["spans"].append({"note_idx": int(r["note_idx"]), "quote": q, "cue": c, "strength": s, "shows": ""})
    loops: dict[tuple, dict] = {}
    for r in loops_rows:
        k = (r["case_id"], r["loop_id"])
        if r["row"] == "open":
            loops[k] = {"loop_id": r["loop_id"], "item": r["item"], "type": r["type"], "opened_note": int(r["note_idx"]),
                        "opened_quote": r["quote"], "recorded": r["recorded"], "unknown": r["unknown"],
                        "question": r.get("question", ""), "events": []}
    for r in loops_rows:
        k = (r["case_id"], r["loop_id"])
        if r["row"] == "event" and k in loops:
            loops[k]["events"].append({"note_idx": int(r["note_idx"]), "quote": r["quote"], "stage": r["stage"],
                                       "link": r["link"], "recorded": r.get("recorded", "")})
    for (cid, _), lp in loops.items():
        out[cid]["loops"].append(lp)
    return dict(out)
