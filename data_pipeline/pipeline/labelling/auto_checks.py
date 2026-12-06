#!/usr/bin/env python3
"""Rule checks on one label set (spans + loops) against the notes. No model, no human; standard library only.

    from auto_checks import check_label
    issues = check_label(label, notes, last_note)   # [{"ref": ("span", i) | ("loop", i) | ("event", i, j), "code", "fail", "message"}]

`fail` issues send the item to the review queue; warnings are recorded only. The checks are the parts of the
codebook a script can test: exact quotes, quote length, the template line, a retry needs an earlier missed contact,
goods provided are not a retry or plan change, safety advice is not a step, no loop in the last note, events come
after the opening, no forward references in `shows`, and the question rules.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re

from common import CUES, LOOP_TYPES, LINKS, STAGES, STRENGTHS, notes_mentioned, quote_in
from rule_checker import BAD_STEMS, FUTURE_OR_FOLLOWUP, NO_CONTACT, PROVISION, TEMPLATE_LINE, YES_NO_START

SAFETY = re.compile(r"\b(911|988|ER\b|emergency room|crisis line)|if (symptoms|pain|it) (worsen|gets worse|spikes)", re.I)


def question_issues(q: str) -> list[str]:
    out = []
    if not q or q.count("?") != 1 or not q.rstrip().endswith("?"):
        out.append("not exactly one question ending in '?'")
    for rx, label in BAD_STEMS:
        if rx.search(q or ""):
            out.append(f"uses {label}")
            break
    if re.search(r"(;|\band\s+(what|which|who|where|why|how)\b)", q or "", re.I):
        out.append("two parts")
    first = re.findall(r"[A-Za-z']+", q or "")[:1]
    if first and first[0].lower() in YES_NO_START:
        out.append("yes/no question")
    if len((q or "").split()) > 30:
        out.append("over 30 words")
    return out


def check_label(label: dict, notes: dict[int, str], last_note: int, missed: list[int] | None = None) -> list[dict]:
    """`missed`: notes recording a missed contact (missed_contact.py); the NO_CONTACT regex is used when None."""
    issues: list[dict] = []

    def add(ref, code, fail, msg):
        issues.append({"ref": ref, "code": code, "fail": fail, "message": msg})

    if missed is None:
        missed = sorted(i for i in notes if NO_CONTACT.search(TEMPLATE_LINE.sub("", notes[i])))
    for i, s in enumerate(label.get("spans", [])):
        ref, n, q = ("span", i), s.get("note_idx"), s.get("quote", "")
        if n not in notes:
            add(ref, "note_missing", True, f"note {n} does not exist")
            continue
        if not quote_in(q, notes[n]):
            add(ref, "quote_not_verbatim", True, f"quote not found in note {n}")
        if len(q.split()) >= 20:
            add(ref, "quote_too_long", True, f"{len(q.split())} words")
        if s.get("cue") not in CUES or s.get("strength") not in STRENGTHS:
            add(ref, "bad_value", True, f"cue {s.get('cue')} / strength {s.get('strength')}")
            continue
        if TEMPLATE_LINE.search(q) or "IF CLIENT RETURNS" in q.upper():
            add(ref, "template_line", True, "the template line is not a cue")
        if s["cue"] == 3 and not any(m <= n for m in missed):
            add(ref, "retry_without_no_contact", True, f"no missed contact at or before note {n}")
        if s["cue"] in (3, 4) and PROVISION.search(q) and not FUTURE_OR_FOLLOWUP.search(q):
            add(ref, "provision_as_cue", True, "goods provided are not a retry or a plan change")
        if s["cue"] in (1, 6) and SAFETY.search(q) and not re.search(r"\b(appointment|schedul|intake|bring|return)", q, re.I):
            add(ref, "safety_advice_as_step", False, "safety advice is not a planned step (codebook Cue 6 'none')")
        if any(r >= n for r in notes_mentioned(s.get("shows", ""))):
            add(ref, "shows_forward_reference", False, "'shows' refers to this or a later note")

    for i, lp in enumerate(label.get("loops", [])):
        ref, o = ("loop", i), lp.get("opened_note")
        if o not in notes:
            add(ref, "note_missing", True, f"note {o} does not exist")
            continue
        if not quote_in(lp.get("opened_quote", ""), notes[o]):
            add(ref, "quote_not_verbatim", True, f"opening quote not found in note {o}")
        if o == last_note:
            add(ref, "opened_in_last_note", True, "terminal-note rule: no loop opens in the last note")
        q = lp.get("opened_quote", "")
        if TEMPLATE_LINE.search(q) or "IF CLIENT RETURNS" in q.upper():
            add(ref, "template_line", True, "the template line does not open a loop")
        if PROVISION.search(q) and not FUTURE_OR_FOLLOWUP.search(q):
            add(ref, "provision_opens_loop", True, "a provision of goods does not open a loop")
        if lp.get("type") not in LOOP_TYPES:
            add(ref, "bad_value", True, f"type {lp.get('type')}")
        for f in ("item", "recorded", "unknown"):
            if not (lp.get(f) or "").strip():
                add(ref, "missing_text", True, f"empty {f}")
        if re.search(r"\blater\b", lp.get("unknown", ""), re.I):
            add(ref, "unknown_says_later", False, "'unknown' should not say 'later'")
        for msg in question_issues(lp.get("question", "")):
            add(ref, "question_rule", False, f"question: {msg}")  # the renderer skips a question that breaks a rule
        for j, e in enumerate(lp.get("events", [])):
            eref, en = ("event", i, j), e.get("note_idx")
            if en not in notes:
                add(eref, "note_missing", True, f"event note {en} does not exist")
                continue
            if en <= o:
                add(eref, "event_not_after_opening", True, f"event note {en} is not after the opening note {o}")
            if not quote_in(e.get("quote", ""), notes[en]):
                add(eref, "quote_not_verbatim", True, f"event quote not found in note {en}")
            if e.get("stage") not in STAGES or e.get("link") not in LINKS:
                add(eref, "bad_value", True, f"stage {e.get('stage')} / link {e.get('link')}")
            if not (e.get("recorded") or "").strip():
                add(eref, "missing_text", True, "empty recorded")
    return issues


def failing_refs(issues: list[dict]) -> set:
    """Refs that must be reviewed; an event failure marks its loop."""
    out = set()
    for x in issues:
        if x["fail"]:
            out.add(x["ref"] if x["ref"][0] != "event" else ("loop", x["ref"][1]))
    return out
