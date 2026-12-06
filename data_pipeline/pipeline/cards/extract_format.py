#!/usr/bin/env python3
"""The "find the items first" format: what Qwen writes in the extract-then-render model, and code turns into a card.

    from extract_format import serialize, parse, to_card
    text = serialize(derive(label, idxs, notes))          # training target, from Claude's labels
    case, info = parse(text, notes, idxs, case_id)        # Qwen's output -> a derived case (same shape as derive())
    card, info = to_card(text, notes, idxs, case_id)      # ... -> the card, written by render_card.render (style 2)

Format (one line per thing; fields separated by " | "):

    Missed contacts: Notes 4, 9                          (or: Missed contacts: none)
    Evidence:
    - Note 2 | cue 1 | clear | "exact words" | shows: setting a next appointment
    Items:
    - Note 2 | appointment | item: the intake | recorded: an intake set for Wednesday | unknown: whether it took place | question: What came of ...?
      - Note 5 | status | explicit | "exact words" | recorded: a check that the intake is still set

"(none)" stands for an empty Evidence or Items list. Loop states are not written: code works them out from the
later mentions (derive_case.loop_state), and derive_case.derive applies the window rules (terminal note, a retry
needs a missed contact, no glosses pointing outside the case) to the parsed output just as to the labels.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re

from common import norm
from derive_case import derive

TYPES = ("appointment", "referral", "application", "document", "request", "client_step", "call_back",
         "crisis_response", "other")
STAGES, LINKS, STRENGTHS = ("status", "done", "outcome"), ("explicit", "unclear"), ("clear", "borderline")
NONE = "(none)"


def _notes(ns) -> str:
    ns = sorted(set(ns))
    if not ns:
        return "none"
    return f"Note {ns[0]}" if len(ns) == 1 else "Notes " + ", ".join(map(str, ns))


def serialize(case: dict) -> str:
    """A derived case (derive_case.derive) -> the text Qwen learns to write."""
    out = [f"Missed contacts: {_notes(case.get('no_contact_notes') or [])}", "Evidence:"]
    spans = sorted(case["spans"], key=lambda s: (s["note_idx"], s["cue"]))
    out += [f'- Note {s["note_idx"]} | cue {s["cue"]} | {s["strength"]} | "{s["quote"]}" | shows: {s["shows"]}'
            for s in spans] or [NONE]
    out.append("Items:")
    loops = sorted(case["loops"], key=lambda lp: lp["opened_note"])
    for lp in loops:
        out.append(f'- Note {lp["opened_note"]} | {lp["type"]} | item: {lp["item"]} | recorded: {lp["recorded"]} | '
                   f'unknown: {lp["unknown"]} | question: {lp.get("question") or ""}')
        out += [f'  - Note {e["note_idx"]} | {e["stage"]} | {e["link"]} | "{e["quote"]}" | recorded: {e["recorded"]}'
                for e in lp["events"]]
    if not loops:
        out.append(NONE)
    return "\n".join(out)


_SPAN = re.compile(r'^- Note (\d+) \| cue ([1-6]) \| (clear|borderline) \| "(.*)" \| shows: (.+)$')
_LOOP = re.compile(r"^- Note (\d+) \| (\w+) \| item: (.+?) \| recorded: (.+?) \| unknown: (.+?) \| question: (.*)$")
_EVENT = re.compile(r'^\s+- Note (\d+) \| (status|done|outcome) \| (explicit|unclear) \| "(.*)" \| recorded: (.+)$')


def snap_quote(quote: str, text: str) -> str | None:
    """The quote as written in the note: exact, or the same words with different spacing/case; else None."""
    if quote and quote in text:
        return quote
    q = norm(quote)
    if not q:
        return None
    flat = " ".join(text.split())
    if q in norm(flat):
        if q in flat:
            return q
        i = flat.lower().find(q.lower())
        if i >= 0:
            return flat[i:i + len(q)]
    return None


def parse(text: str, notes: dict[int, str], idxs: list[int], case_id: str | None = None,
          client=None) -> tuple[dict, dict]:
    """Qwen's output -> (derived case, info). Lines that do not parse, cite a note outside the case or quote words
    not in the note are dropped and counted in info; the rest goes through derive() like a label."""
    inside = set(idxs)
    info = {"bad_lines": 0, "outside_case": 0, "quote_not_found": 0, "unknown_type": 0, "missed_line": False}
    missed: list[int] = []
    spans, loops = [], []
    part = None
    for line in text.splitlines():
        if not line.strip() or line.strip() == NONE:
            continue
        if line.startswith("Missed contacts:"):
            info["missed_line"] = True
            missed = [int(x) for x in re.findall(r"\d+", line) if int(x) in inside]
            continue
        if line.strip() in ("Evidence:", "Items:"):
            part = line.strip()
            continue
        if part == "Evidence:" and (m := _SPAN.match(line)):
            n, quote = int(m[1]), m[4]
            if n not in inside:
                info["outside_case"] += 1
                continue
            q = snap_quote(quote, notes[n])
            if q is None:
                info["quote_not_found"] += 1
                continue
            spans.append({"note_idx": n, "cue": int(m[2]), "strength": m[3], "quote": q, "shows": m[5].strip()})
        elif part == "Items:" and (m := _EVENT.match(line)):
            if not loops:
                info["bad_lines"] += 1
                continue
            n = int(m[1])
            if n not in inside:
                info["outside_case"] += 1
                continue
            q = snap_quote(m[4], notes[n]) or m[4]  # event quotes are not shown on the card
            loops[-1]["events"].append({"note_idx": n, "stage": m[2], "link": m[3], "quote": q, "recorded": m[5].strip()})
        elif part == "Items:" and (m := _LOOP.match(line)):
            n, typ = int(m[1]), m[2]
            if n not in inside:
                info["outside_case"] += 1
                loops.append({"events": [], "_drop": True})  # keep its later mentions from attaching to the previous item
                continue
            if typ not in TYPES:
                info["unknown_type"] += 1
                typ = "other"
            loops.append({"item": m[3].strip(), "type": typ, "opened_note": n, "recorded": m[4].strip(),
                          "unknown": m[5].strip(), "question": m[6].strip(), "events": [],
                          "loop_id": f"L{len(loops) + 1}"})
        else:
            info["bad_lines"] += 1
    loops = [lp for lp in loops if not lp.get("_drop")]
    label = {"client": client, "unit_id": case_id, "spans": spans, "loops": loops}
    case = derive(label, idxs, notes, case_id, missed)
    info.update(n_spans=len(case["spans"]), n_loops=len(case["loops"]),
                n_crisis=sum(lp["type"] == "crisis_response" for lp in case["loops"]),
                n_open_crisis=sum(lp["type"] == "crisis_response" and lp["state"] != "closed" for lp in case["loops"]))
    return case, info


def to_card(text: str, notes: dict[int, str], idxs: list[int], case_id: str | None = None, client=None,
            style: int = 2) -> tuple[str, dict]:
    from render_card import render
    case, info = parse(text, notes, idxs, case_id, client)
    card, rinfo = render(case, notes, style)
    return card, {**info, **{"render_" + k: v for k, v in rinfo.items()}}
