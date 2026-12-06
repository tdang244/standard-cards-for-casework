#!/usr/bin/env python3
"""Build the card text for one derived case (codebook v1.0 section 5), and check it with baseline/rule_checker.py.

    from render_card import render
    card, info = render(derive(label, idxs, notes), notes)

Seen: at most 5 lines, one from each third of the case first, then one per new note with at most 2 per cue, clear
before borderline, spans that connect notes preferred; borderline spans only while Seen has fewer than 3 lines, and never a span whose gloss
describes something missing. Slots are not filled for their own sake: a case with 2 clear spans gets 2 or 3 lines.
Can't tell: open crisis responses first, then link not established, then outcome not written (most-mentioned items
first; an item with no later mention needs 3 later notes in the case); "cue not shown" lines only bring the list up to 2 (at most one "nothing fits"), plus the Tries-again line
when goods were provided; at most 4, never a closed item. To talk about: the question of the first Can't tell item
that passes the question rules. Any line that still breaks a hard rule is dropped and the card re-checked.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re

from common import CUES, LOOKED_FOR, notes_mentioned
from derive_case import item_words, thirds
from rule_checker import PROVISION, check_card, hard_violations

MAX_SEEN, MAX_CANT, MAX_PER_NOTE, MAX_CUE_LINES = 5, 4, 2, 2
MIN_BEFORE_BORDERLINE = 3  # borderline spans only while Seen has fewer lines than this
MIN_CANT = 2  # "cue not shown" lines only bring Can't tell up to this many
MIN_NOTES_AFTER = 3  # an outcome-not-written line needs this many later notes in the case (or a later mention)
ABSENCE = re.compile(r"\bno\b[^.;]{0,40}\b(written|recorded|shown|made|noted)\b|\bwithout (a|any)\b|"
                     r"\bnot (written|recorded|shown)\b|\bnothing\b", re.I)
FALLBACK_QUESTION = "Across these notes, which steps are still open?"


def _span_score(s: dict, case: dict) -> tuple:
    """clear first; then spans that connect notes (a check, a retry, a change, or a later mention of a loop item)."""
    event_quotes = [e["quote"] for lp in case["loops"] for e in lp["events"] if e["note_idx"] == s["note_idx"]]
    connects = s["cue"] in (2, 3, 4) or any(s["quote"] in q or q in s["quote"] for q in event_quotes)
    return (s["strength"] == "clear", connects, s["cue"] in (1, 2, 3, 4), s["note_idx"])


def pick_seen(case: dict) -> list[dict]:
    by_quote: dict[tuple, dict] = {}
    for s in case["spans"]:
        if ABSENCE.search(s.get("shows", "")):
            continue  # an absence is not evidence (teammate review, client 83)
        k = (s["note_idx"], s["quote"])
        if k not in by_quote or _span_score(s, case) > _span_score(by_quote[k], case):
            by_quote[k] = s  # one line per quote, keeping its strongest cue
    ranked = sorted(by_quote.values(), key=lambda s: _span_score(s, case), reverse=True)
    chosen: list[dict] = []
    per_note: dict[int, int] = {}

    def allowed(s: dict) -> bool:
        return s["strength"] == "clear" or len(chosen) < MIN_BEFORE_BORDERLINE

    def take(s: dict) -> None:
        chosen.append(s)
        per_note[s["note_idx"]] = per_note.get(s["note_idx"], 0) + 1

    for part in thirds(case["note_idxs"]):
        best = next((s for s in ranked if s["note_idx"] in part and s not in chosen and allowed(s)), None)
        if best and len(chosen) < MAX_SEEN:
            take(best)
    # new notes and new cues first, then repeats: a few different observations rather than five of one kind
    for note_cap, cue_cap in ((1, 1), (1, 2)):  # no third pass of repeats: slots are not filled for their own sake
        for s in ranked:
            if len(chosen) >= MAX_SEEN:
                break
            if (s not in chosen and allowed(s) and per_note.get(s["note_idx"], 0) < note_cap
                    and sum(x["cue"] == s["cue"] for x in chosen) < cue_cap):
                take(s)
    return sorted(chosen, key=lambda s: (s["note_idx"], -s["cue"]))


def _notes_phrase(ns: list[int]) -> str:
    ns = sorted(set(ns))
    if len(ns) == 1:
        return f"Note {ns[0]}"
    return "Notes " + ", ".join(map(str, ns[:-1])) + f" and {ns[-1]}"


def name_the_item(unknown: str, item: str, recorded: str) -> str:
    """'whether it was submitted' -> 'whether the housing application was submitted' when the line does not name it."""
    if item_words(item) & item_words(unknown + " " + recorded) or not re.search(r"\bit\b", unknown):
        return unknown
    return re.sub(r"\bit\b", item, unknown, count=1)


def cant_tell_items(case: dict) -> list[dict]:
    """Candidate Can't tell lines in priority order: {'text', 'loop' or None}."""
    out = []
    for lp in sorted((lp for lp in case["loops"] if lp["state"] == "ambiguous"), key=lambda lp: lp["opened_note"]):
        e = next(e for e in reversed(lp["events"]) if e["link"] == "unclear")
        before = [lp["opened_note"]] + [x["note_idx"] for x in lp["events"] if x["link"] == "explicit" and x["note_idx"] < e["note_idx"]]
        where = "" if set(before) <= set(notes_mentioned(lp["item"])) else f" from {_notes_phrase(before)}"  # no "Note 64 from Note 64"
        out.append({"loop": lp, "text": f"Note {e['note_idx']}: records {e['recorded']}; it does not say whether this was "
                                        f"{lp['item']}{where}"})
    after = lambda lp: sum(i > lp["opened_note"] for i in case["note_idxs"])
    # an item opened near the end of the case has had no time for an outcome: not a gap worth a line
    open_loops = [lp for lp in case["loops"] if lp["state"] in ("monitored-open", "silent-open")
                  and (lp["events"] or after(lp) >= MIN_NOTES_AFTER or lp["type"] == "crisis_response")]
    for lp in sorted(open_loops, key=lambda lp: (-len(lp["events"]), lp["opened_note"])):
        if lp["events"]:
            e = lp["events"][-1]
            k, rec = e["note_idx"], e["recorded"]
        else:
            k, rec = lp["opened_note"], lp["recorded"]
        out.append({"loop": lp, "text": f"Note {k}: records {rec}; the notes do not say {name_the_item(lp['unknown'], lp['item'], rec)}"})
    crisis = lambda c: c["loop"]["type"] != "crisis_response"
    out.sort(key=crisis)  # stable: open crisis responses first, the rest keep their order
    present = {s["cue"] for s in case["spans"]}
    cue_lines = []
    if 3 not in present:
        if case["no_contact_notes"]:
            cue_lines.append(f"{CUES[3][0]}: {_notes_phrase(case['no_contact_notes'][:1])} records a missed contact; "
                             f"no attempt after it is written")
        else:
            cue_lines.append(f"{CUES[3][0]}: no missed contact is written in these notes")
    cue_lines += [f"{CUES[c][0]}: nothing in these notes fits" for c in (1, 2, 4, 5, 6) if c not in present]
    out += [{"loop": None, "text": t, "cue_line": True} for t in cue_lines]
    seen_items: list[tuple[set, dict]] = []
    kept = []

    def separate_crises(a: dict, b: dict) -> bool:
        # each crisis is its own episode: "the in-office crisis response for self-harm risk" (Note 139) is not
        # "the 911 crisis response in the office" (Note 142), though they share "crisis", "response" and "office"
        return a["type"] == b["type"] == "crisis_response" and a["opened_note"] != b["opened_note"]

    for c in out:  # one line per item: two loops can name the same item (re-opened in a later chunk)
        if c["loop"] is not None:
            w = item_words(c["loop"]["item"])
            # same item only if they share 2+ content words ("the 911 call in Note 7" is not "the 911 call in Note 3")
            if any(len(w & s) >= max(2, 0.6 * min(len(w), len(s))) and not separate_crises(c["loop"], lp)
                   for s, lp in seen_items if s):
                continue
            seen_items.append((w, c["loop"]))
        kept.append(c)
    return kept


def compose(seen: list[dict], cant: list[dict], question: str) -> str:
    lines = [LOOKED_FOR, "Seen:"]
    lines += [f'- Note {s["note_idx"]}: "{s["quote"]}" may show {s["shows"]}' for s in seen] or ["- None"]
    lines += ["Can't tell:"] + [f"- {c['text']}" for c in cant]
    lines.append(f"To talk about: {question}")
    return "\n".join(lines)


STYLE2_CAPS = {"crisis": 2, "link": 1, "outcome": 1}  # Can't tell lines per kind of gap (card style 2)
STYLE2_OUTCOME_AFTER = 6  # style 2: an outcome-not-written line needs a later mention or this many later notes
STYLE2_MAX_QUOTE = 15  # style 2: Seen quotes of at most this many words


def style2_cant(cands: list[dict], case: dict) -> list[dict]:
    """Card style 2 (after the first LoRA run): at most one 'was this the same item?' line and one 'outcome not
    written' line, up to two crisis lines, so Can't tell holds 1-4 lines that each earn their place instead of
    always 4 (the tuned model learned to fill 4 slots with link questions, often between unrelated items)."""
    used, out = {k: 0 for k in STYLE2_CAPS}, []
    for c in cands:
        lp = c["loop"]
        if lp is None:
            out.append(c)
            continue
        kind = "crisis" if lp["type"] == "crisis_response" else "link" if lp["state"] == "ambiguous" else "outcome"
        if kind == "outcome" and not lp["events"] and sum(i > lp["opened_note"] for i in case["note_idxs"]) < STYLE2_OUTCOME_AFTER:
            continue
        if used[kind] < STYLE2_CAPS[kind]:
            used[kind] += 1
            out.append(c)
    return out


def render(case: dict, notes: dict[int, str], style: int = 1) -> tuple[str, dict]:
    """style 1: the cards of the first LoRA run. style 2: see style2_cant() and STYLE2_MAX_QUOTE."""
    case_notes = {i: notes[i] for i in case["note_idxs"]}
    closed = [lp["item"] for lp in case["loops"] if lp["state"] == "closed"]
    missed = case.get("no_contact_notes")
    if style == 2:
        short = [s for s in case["spans"] if len(s["quote"].split()) <= STYLE2_MAX_QUOTE]
        seen = pick_seen(dict(case, spans=short))
    else:
        seen = pick_seen(case)
    cands = cant_tell_items(case)
    if style == 2:
        cands = style2_cant(cands, case)
    # Keep a slot for the "tries again" line when goods were provided but no retry is shown: the confusion to avoid.
    provisions = any(PROVISION.search(notes[i]) for i in case["note_idxs"])
    reserve = 1 if provisions and 3 not in {s["cue"] for s in case["spans"]} else 0
    loop_lines = [c for c in cands if c["loop"] is not None][:MAX_CANT - reserve]
    tries = [c for c in cands if c["loop"] is None and c["text"].startswith(CUES[3][0])]
    nothing = [c for c in cands if c["loop"] is None and c not in tries]
    room = min(MAX_CUE_LINES, MAX_CANT - len(loop_lines))
    want = max(MIN_CANT - len(loop_lines), reserve)
    cue_lines = (tries + nothing[:1])[:min(room, want)]
    cant = loop_lines + cue_lines
    questions = [c["loop"]["question"] for c in cant if c["loop"] and c["loop"].get("question")]
    questions += [lp["question"] for lp in case["loops"] if lp.get("question") and lp["question"] not in questions]
    q_ok = None
    for q in questions:
        probe = compose([], [], q)
        if not [v for v in hard_violations(check_card(probe, case_notes, missed=missed)) if v["code"].startswith("question")
                or v["code"] == "bad_question_stem"]:
            q_ok = q
            break
    question = q_ok or FALLBACK_QUESTION
    dropped = []
    for _ in range(12):
        card = compose(seen, cant, question)
        hard = hard_violations(check_card(card, case_notes, closed, missed))
        if not hard:
            break
        v = hard[0]
        where = v.get("where") or ""
        seen_hit = [s for s in seen if where == f"Note {s['note_idx']}"]
        cant_hit = [c for c in cant if f"- {c['text']}"[:70] == where]
        if v["code"] in ("max_per_note", "early_note_bias"):
            break  # selection already respects these; leave for review
        if cant_hit:
            cant.remove(cant_hit[0])
            dropped.append((v["code"], cant_hit[0]["text"][:60]))
            if cant_hit[0]["loop"] is not None:  # refill the slot with the next open item
                spare = next((c for c in cands if c["loop"] is not None and c not in cant and c is not cant_hit[0]
                              and c["text"][:60] not in [d[1] for d in dropped]), None)
                if spare:
                    cant.insert(sum(c["loop"] is not None for c in cant), spare)
        elif seen_hit:
            seen.remove(seen_hit[0])
            dropped.append((v["code"], seen_hit[0]["quote"][:60]))
        else:
            break
    hard = hard_violations(check_card(card, case_notes, closed, missed))
    return card, {"hard_violations": [v["code"] for v in hard], "dropped": dropped,
                  "question_fallback": q_ok is None, "n_seen": len(seen), "n_cant_tell": len(cant),
                  "crisis": [c["loop"]["item"] for c in cant if c["loop"] and c["loop"]["type"] == "crisis_response"]}
