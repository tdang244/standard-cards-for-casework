#!/usr/bin/env python3
"""Step 1 of the evaluation: code failure modes from the RAW cards (not the summary flags).

Mechanical codes are computed from the text. Semantic codes (cue label does not fit the quote;
a gap the same note contradicts) are single-coder judgments written out below so they can be audited
and overruled. Writes one CSV row per Seen / Can't-tell line and prints counts.

    python code_failures.py results/baseline-3523784/predictions.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from card_parser import parse_card

HERE = Path(__file__).resolve().parent
PROMPTS = ["v0_minimal", "v1_user_draft", "v2_adjusted", "v3_three_examples"]

# (prompt, client, note, first 22 chars of the quote). CLEAR = the quoted words do not describe the named cue.
CUE_MISMATCH_CLEAR = [
    ("v0_minimal", "33", 7, "This writer provided a "),
    ("v0_minimal", "10", 8, "Client also reported cu"),
    ("v0_minimal", "10", 4, "Laundry voucher status "),
    ("v0_minimal", "59", 1, "Case Manager went over "),
    ("v0_minimal", "59", 1, "Case Manager tried agai"),
    ("v1_user_draft", "10", 6, "provided clothing from "),
    ("v2_adjusted", "10", 6, "provided clothing from "),
    ("v1_user_draft", "59", 0, "Referral sent, client "),
    ("v3_three_examples", "59", 11, "Case Manager gave ONE "),
    ("v1_user_draft", "10", 4, "set up a plan for clie"),
    ("v3_three_examples", "10", 4, "set up a plan for clie"),
    ("v1_user_draft", "10", 2, "completed an ROI so [O"),
    ("v2_adjusted", "10", 2, "completed an ROI so [O"),
    ("v3_three_examples", "10", 2, "completed an ROI so [O"),
]
# ARGUABLE = defensible but a stretch.
CUE_MISMATCH_ARGUABLE = [
    ("v0_minimal", "33", 5, "This writer also had [N"),
    ("v1_user_draft", "33", 5, "This writer also had [N"),
    ("v2_adjusted", "33", 5, "This writer also had [N"),
    ("v3_three_examples", "59", 3, "Case Manager went over "),
    ("v1_user_draft", "10", 12, "completed [ORG] intake "),
    ("v3_three_examples", "10", 12, "completed [ORG] intake "),
    ("v1_user_draft", "10", 13, "coordinated with [ORG]"),
    ("v1_user_draft", "59", 1, "set up a plan for repl"),
    ("v2_adjusted", "59", 1, "set up a plan for repl"),
]
# Can't-tell line contradicted by the note it cites ("Provided clothing from closet" is in note 6).
GAP_CONTRADICTED = [
    ("v1_user_draft", "10", 6, "doesn't say whether the clothing was provided"),
    ("v3_three_examples", "10", 6, "doesn't say whether the clothing from the closet was provided"),
]
SCHEDULE_RE = re.compile(r"scheduled|set up|set an appt|next visit|next contact|appointment|check-in|next call|housing appointment set", re.I)
TEMPLATE_Q = re.compile(r"^how do we ensure that when a client", re.I)


def key_match(entries: list[tuple], prompt: str, cid: str, note: int, text: str) -> bool:
    return any(p == prompt and c == cid and n == note and text.startswith(t[:22]) for p, c, n, t in entries)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--cases", type=Path, default=HERE / "data" / "pilot_cases.jsonl")
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    rows = {(r["prompt"], r["case_id"]): r for r in map(json.loads, args.predictions.read_text(encoding="utf-8").splitlines())}
    cases = {c["case_id"]: c for c in map(json.loads, args.cases.read_text(encoding="utf-8").splitlines())}
    out_rows: list[dict] = []
    card_info: dict = {}

    for (prompt, cid), r in sorted(rows.items()):
        notes = {n["note_idx"]: " ".join(n["text"].split()) for n in cases[cid]["notes"]}
        last = max(notes)
        parsed = parse_card(r["card"] + ("" if "To talk about:" in r["card"] else "\nTo talk about:"), notes)
        seen, cant = parsed["seen"], parsed["cant_tell"]
        card_info[(prompt, cid)] = {"seen": seen, "cant": cant, "cut_off": bool(r.get("hit_max_new_tokens")),
                                    "question": parsed["to_talk_about"] if "To talk about:" in r["card"] else None, "last": last}
        for s in seen:
            code = []
            if not s.get("quote_exact"):
                other = [i for i, t in notes.items() if i != s["note"] and s["quote"].lower() in t.lower()]
                if s.get("quote_exact_ignoring_case_and_space"):
                    code.append("quote:case_only")
                elif other:
                    code.append("quote:wrong_note")
                elif any(w in s["quote"].lower() for w in ("tried again after no contact",)):
                    code.append("quote:fabricated_cue_echo")
                else:
                    code.append("quote:reworded")
            if key_match(CUE_MISMATCH_CLEAR, prompt, cid, s["note"], s["quote"]):
                code.append("cue:mismatch_clear")
            elif key_match(CUE_MISMATCH_ARGUABLE, prompt, cid, s["note"], s["quote"]):
                code.append("cue:mismatch_arguable")
            out_rows.append({"prompt": prompt, "client": cid, "section": "seen", "note": s["note"], "text": s["quote"],
                             "shows": s["shows"], "codes": ";".join(code)})
        for c in cant:
            code = []
            refs = [int(x) for x in re.findall(r"note (\d+)", c["text"], re.I)]
            if c["note"] is not None and any(m > c["note"] for m in refs):
                code.append("gap:forward_ref")
            if c["note"] is not None and any(m == c["note"] for m in refs):
                code.append("gap:self_ref")
            if c["text"].startswith('"') or (c["note"] is not None and "doesn't" not in c["text"] and "unclear" not in c["text"].lower()
                                              and "no " not in c["text"].lower()[:20]):
                code.append("gap:quotes_note_not_a_gap")
            if any(p == prompt and cc == cid and n == c["note"] and t[:30] in c["text"] for p, cc, n, t in GAP_CONTRADICTED):
                code.append("gap:contradicted_by_own_note")
            out_rows.append({"prompt": prompt, "client": cid, "section": "cant_tell", "note": c["note"], "text": c["text"],
                             "shows": "", "codes": ";".join(code)})

    out = args.output or args.predictions.with_name("failure_coding.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)

    # ---- counts
    seen_n = sum(len(v["seen"]) for v in card_info.values())
    cant_n = sum(len(v["cant"]) for v in card_info.values())
    print(f"cards: {len(card_info)} | Seen lines: {seen_n} | Can't-tell lines: {cant_n}\n")

    over = {k: (len(v["seen"]) > 5, len(v["cant"]) > 4) for k, v in card_info.items()}
    union = [k for k, (a, b) in over.items() if a or b]
    print("1. CAP / RUNAWAY: cards over a cap:", len(union), "of", len(card_info))
    for p in PROMPTS:
        print("   ", p, sum(1 for k in union if k[0] == p), "of 3")
    print("    Seen>5:", sum(a for a, _ in over.values()), "cards | Can't tell>4:", sum(b for _, b in over.values()),
          "cards | cut off at the limit:", [k for k, v in card_info.items() if v["cut_off"]])

    codes = Counter()
    for r in out_rows:
        for c in r["codes"].split(";"):
            if c:
                codes[(r["section"], c)] += 1
    print("\n2. CAN'T-TELL line defects (of", cant_n, "lines):")
    for c in ["gap:forward_ref", "gap:self_ref", "gap:quotes_note_not_a_gap", "gap:contradicted_by_own_note"]:
        print("   ", c, codes[("cant_tell", c)])
    bad_lines = sum(1 for r in out_rows if r["section"] == "cant_tell" and r["codes"])
    print("    lines with at least one defect:", bad_lines)
    print("    cards whose Can't-tell lines all cite one note (>=3 lines):")
    for k, v in sorted(card_info.items()):
        ns = [c["note"] for c in v["cant"]]
        if len(ns) >= 3 and len(set(ns)) == 1:
            print("       ", k, f"{len(ns)} lines, all Note {ns[0]}")

    print("\n3. CUE LABEL does not fit the quote (manual, single coder):")
    print("    clear:", codes[("seen", "cue:mismatch_clear")], "| arguable:", codes[("seen", "cue:mismatch_arguable")], "| of", seen_n, "Seen lines")
    print("    quote problems:", {c: n for (s, c), n in codes.items() if c.startswith("quote:")})

    print("\n4. EARLY-NOTE BIAS when the caps are respected (Seen lines by note position):")
    for k, v in sorted(card_info.items()):
        if len(v["seen"]) == 0 or over[k][0]:
            continue
        idx = [s["note"] for s in v["seen"] if s["note"] is not None]
        half = v["last"] / 2
        sched_notes = [i for i, t in {n["note_idx"]: n["text"] for n in cases[k[1]]["notes"]}.items() if SCHEDULE_RE.search(t)]
        late_sched = [i for i in sched_notes if i > half]
        print(f"    {k[0]:18s} client {k[1]}: cited notes {sorted(set(idx))} of 0..{v['last']}; "
              f"later-half notes with scheduling words: {len(late_sched)}, cited: {len(set(idx) & set(late_sched))}")

    print("\n5. QUESTIONS:")
    qs = {k: v["question"] for k, v in card_info.items() if v["question"]}
    tmpl = [k for k, q in qs.items() if TEMPLATE_Q.match(q)]
    print("    cards with a question:", len(qs), "| start 'How do we ensure that when a client':", len(tmpl), tmpl)
    print("\nwrote", out)


if __name__ == "__main__":
    main()
