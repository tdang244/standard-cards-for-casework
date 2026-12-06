#!/usr/bin/env python3
"""Cut cases from labels and derive each case's loop states (codebook v1.0 sections 2 and 4).

    from derive_case import windows, derive
    for idxs in windows(sorted(notes)):          # training: windows of 12 notes, stride 6
        case = derive(label, idxs, notes)

A label covers a whole training client (or one dev/test case). `derive` keeps what falls inside the case:
spans in its notes; loops opened in it but not in its last note (terminal-note rule); events after the opening and
inside the case. The state is then: closed (explicit outcome), ambiguous (an unclear link, no explicit outcome),
monitored-open (only explicit status/done mentions), silent-open (no mention).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re

from common import CUES, notes_mentioned
from rule_checker import NO_CONTACT, TEMPLATE_LINE

WINDOW, STRIDE = 12, 6
DEFAULT_SHOWS = {1: "setting a next step", 2: "following up on earlier work", 3: "trying again after no contact",
                 4: "adapting the plan to a change", 5: "planning with the client", 6: "saying who does what"}
assert set(DEFAULT_SHOWS) == set(CUES)


def windows(idxs: list[int], size: int = WINDOW, stride: int = STRIDE) -> list[list[int]]:
    """Consecutive windows over the sorted note numbers; the last window always ends at the final note."""
    idxs = sorted(idxs)
    if len(idxs) <= size:
        return [idxs]
    starts = list(range(0, len(idxs) - size + 1, stride))
    if starts[-1] + size < len(idxs):
        starts.append(len(idxs) - size)
    return [idxs[s:s + size] for s in starts]


def no_contact_notes(notes: dict[int, str], idxs: list[int], missed=None) -> list[int]:
    """Notes recording a missed contact: from missed_contact.py when given (`missed`), else the NO_CONTACT regex."""
    if missed is not None:
        return [i for i in idxs if i in set(missed)]
    return [i for i in idxs if NO_CONTACT.search(TEMPLATE_LINE.sub("", notes[i]))]


_NOTE_REF = r"(?:Notes? \d+(?:(?:, | and )\d+)*)"
_REF_PHRASE = re.compile(r",?\s*\b(?:(?:set up|opened|started|made|noted|raised|requested|sent|given|discussed|scheduled|"
                         r"planned|recorded|mentioned)\s+)?(?:from|in|since|on|at|of)\s+" + _NOTE_REF)


def trim_gloss(shows: str, ok) -> str | None:
    """Drop 'from Note 23'-style phrases that cite a note `ok` rejects; None if the gloss is no use without them."""
    def cut(m):
        return m.group(0) if all(ok(r) for r in notes_mentioned(m.group(0))) else ""
    out = re.sub(r"\s{2,}", " ", _REF_PHRASE.sub(cut, shows)).strip(" ,")
    if any(not ok(r) for r in notes_mentioned(out)) or len(out.split()) < 3:
        return None
    return out


def loop_state(events: list[dict]) -> str:
    if any(e["stage"] == "outcome" and e["link"] == "explicit" for e in events):
        return "closed"
    if any(e["link"] == "unclear" for e in events):
        return "ambiguous"
    return "monitored-open" if events else "silent-open"


def derive(label: dict, idxs: list[int], notes: dict[int, str], case_id: str | None = None, missed=None) -> dict:
    """`missed`: all notes of the client that record a missed contact (missed_contact.load), or None for the regex."""
    idxs = sorted(idxs)
    inside, last = set(idxs), idxs[-1]
    missed = no_contact_notes(notes, idxs, missed)
    spans = []
    for s in label.get("spans", []):
        n = s["note_idx"]
        if n not in inside:
            continue
        if s["cue"] == 3 and not any(m <= n for m in missed):
            continue  # a retry needs a missed contact inside the case
        s = dict(s)
        ok = lambda r, n=n: r in inside and r < n  # never point at a note outside the case or ahead of this one
        if not s.get("shows"):
            s["shows"] = DEFAULT_SHOWS[s["cue"]]
        elif any(not ok(r) for r in notes_mentioned(s["shows"])):
            s["shows"] = trim_gloss(s["shows"], ok) or DEFAULT_SHOWS[s["cue"]]
        spans.append(s)
    loops = []
    for lp in label.get("loops", []):
        o = lp["opened_note"]
        if o not in inside or o == last:
            continue
        ev = sorted((e for e in lp.get("events", []) if e["note_idx"] in inside and e["note_idx"] > o),
                    key=lambda e: e["note_idx"])
        loops.append({**lp, "events": ev, "state": loop_state(ev)})
    return {"case_id": case_id or str(label.get("unit_id", label.get("client"))), "client": label.get("client"),
            "note_idxs": idxs, "spans": spans, "loops": loops, "no_contact_notes": missed}


def thirds(idxs: list[int]) -> list[set[int]]:
    n = len(idxs)
    cut = [0, (n + 2) // 3, (2 * n + 2) // 3, n]
    return [set(idxs[cut[k]:cut[k + 1]]) for k in range(3)]


_WORD = re.compile(r"[a-z]{4,}")


def item_words(text: str) -> set[str]:
    stop = {"that", "this", "with", "from", "into", "their", "client", "case", "notes", "note", "request", "the"}
    return {w for w in _WORD.findall(text.lower()) if w not in stop}
