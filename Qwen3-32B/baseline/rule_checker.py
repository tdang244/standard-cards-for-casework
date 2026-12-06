"""Check a generated card against the prompt's rules and the case notes. Standard library only, no torch.

    from rule_checker import check_card, feedback_text
    violations = check_card(card_text, {note_idx: text, ...})

Each violation is {"code", "hard", "message", "where"}. "hard" violations trigger one retry in run_baseline.py;
"soft" ones are only recorded for a human to look at. The rules come from the prompt and the teammate's feedback:
cue fit, Can't tell grounding, coverage across the case, question style, plus the structural rules.
These are heuristics (regex and word overlap), not a judge: a clean result does not mean the card is right.
"""

from __future__ import annotations

import re

from card_parser import MAX_CANT_TELL, MAX_SEEN, parse_card

TEMPLATE_LINE = re.compile(r"\*{3}\s*IF CLIENT RETURNS.*?\*{3}", re.I | re.S)
NO_CONTACT = re.compile(
    r"no answer|did not answer|didn'?t answer|\bLVM\b|voicemail|left (a )?(voice)?message|unable to reach|"
    r"(could not|couldn'?t) reach|no contact|missed (phone )?(call|contact|appointment|visit|intake)|"
    r"(did not|didn'?t|could not|couldn'?t) connect|no response|no call back|not reachable|"
    r"(not|n'?t) (been )?able to reach", re.I)
RETRY_LABEL = re.compile(r"tr(y|ies|ying) again|\bretr(y|ies|ied)\b|after (a )?(failed|no|missed)[\w ]{0,15}contact|"
                         r"failed contact|no contact|second attempt|reach(ed|ing)? again", re.I)
PLAN_CHANGE_LABEL = re.compile(r"plan (chang|adjust|revis)|chang\w+ (the|a|his|her|their) plan|adapt|amend|revis|"
                               r"reschedul|\bpaus|adjust", re.I)
PROVISION = re.compile(
    r"(?i:\b(provided|gave|given|provides|issued)\b.{0,60}\b(voucher|bus pass|bus tokens?|gift card|clothing|clothes|"
    r"hygiene|food|phone|shirt|supplies|kit|items?|socks)\b)|\b[A-Z0-9$ ]{6,}\bPROVIDED\b", re.S)
FUTURE_OR_FOLLOWUP = re.compile(r"\b(next|appointment|schedul|follow|check|call|plan|reschedul|set up|confirm)", re.I)
FOLLOWUP_WORD = re.compile(r"schedul|appointment|follow|check|called|referral|set up|reschedul|confirm|pending|application", re.I)
GAP_WORDS = re.compile(r"\b(not|n't|no|nothing|without|unclear|unknown|silent|never|neither|nor|missing|absent|doesn)", re.I)
LATER_WORDS = re.compile(r"\b(later|next note|following note|subsequent|after this note|after note)", re.I)
BAD_STEMS = [
    (re.compile(r"how (do|can|will|would|might|should|could) we (ensure|make sure|guarantee|keep|get|help)", re.I), "'how do we ensure/make sure'"),
    (re.compile(r"\bensure\b|make sure", re.I), "'ensure' or 'make sure'"),
    (re.compile(r"follow(s|ing)?[- ]?through", re.I), "follow-through framing"),
    (re.compile(r"hold .{0,20}accountable", re.I), "'accountable'"),
    (re.compile(r"why (did|didn'?t|has|hasn'?t) (the )?(worker|case ?manager|caseworker)", re.I), "asking the worker to justify"),
]
YES_NO_START = {"do", "does", "did", "is", "are", "was", "were", "can", "could", "should", "would", "will", "has", "have", "had"}
STOP = {"whether", "client", "case", "manager", "notes", "note", "happened", "said", "says", "doesn", "mention", "record",
        "records", "state", "states", "show", "shows", "that", "this", "with", "from", "have", "were", "what", "when",
        "about", "after", "before", "later", "earlier", "there", "their", "them", "then", "than", "also"}


def _v(code: str, hard: bool, message: str, where: str = "") -> dict:
    return {"code": code, "hard": hard, "message": message, "where": where}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def check_card(card: str, notes: dict[int, str], closed_items: list[str] | None = None,
               missed: list[int] | None = None) -> list[dict]:
    """`closed_items`: names of items the labels show as closed (v2 training cards); listing one under Can't tell is hard.
    `missed`: notes known to record a missed contact (v2 missed_contact.py); the NO_CONTACT regex is used when None."""
    parsed = parse_card(card, notes)
    if not parsed["sections_ok"]:
        return [_v("sections_missing", True, "The card must have Looked for, Seen, Can't tell and To talk about, in that order.")]
    out: list[dict] = []
    idxs = sorted(notes)
    last = idxs[-1] if idxs else None
    flags = parsed["flags"]

    # --- structure
    if len(parsed["seen"]) > MAX_SEEN:
        out.append(_v("over_cap_seen", True, f"Keep at most {MAX_SEEN} lines under Seen (you wrote {len(parsed['seen'])})."))
    if len(parsed["cant_tell"]) > MAX_CANT_TELL:
        out.append(_v("over_cap_cant_tell", True, f"Keep at most {MAX_CANT_TELL} lines under Can't tell (you wrote {len(parsed['cant_tell'])})."))
    q = (parsed["to_talk_about"] or "").strip()
    if not flags["one_to_talk_about"] or q.count("?") != 1:
        out.append(_v("question_not_single", True, "Write exactly one question under To talk about, ending with one question mark."))

    seen_by_note: dict[int, int] = {}
    for s in parsed["seen"]:
        if s.get("unparsed"):
            out.append(_v("seen_format", True, f"This Seen line is not in the format Note [number]: \"[exact words]\" may show [item]: {s['raw'][:60]}", s["raw"][:60]))
            continue
        n, quote, shows = s["note"], s["quote"], s["shows"] or ""
        seen_by_note[n] = seen_by_note.get(n, 0) + 1
        where = f"Note {n}"
        if n not in notes:
            out.append(_v("note_missing", True, f"Note {n} does not exist in this case.", where))
            continue
        if not s.get("quote_exact"):
            out.append(_v("quote_not_verbatim", True, f"The quote for Note {n} is not copied exactly from that note: \"{quote[:60]}\"", where))
        if len(quote.split()) >= 20:
            out.append(_v("quote_too_long", True, f"The quote for Note {n} has {len(quote.split())} words; keep it under 20.", where))
        if "may show" not in s["raw"]:
            out.append(_v("no_tentative_wording", False, f"Use 'may show' for the Note {n} line.", where))

        # --- cue fit
        if TEMPLATE_LINE.search(quote) or "IF CLIENT RETURNS" in quote.upper():
            out.append(_v("template_line_as_cue", True, f"The Note {n} quote is the template line 'IF CLIENT RETURNS...', which is not a next step or any other item. Remove it.", where))
            continue
        is_retry = bool(RETRY_LABEL.search(shows))
        is_change = bool(PLAN_CHANGE_LABEL.search(shows))
        if is_retry:
            earlier = [i for i in idxs if i <= n and (i in missed if missed is not None
                                                       else NO_CONTACT.search(TEMPLATE_LINE.sub("", notes[i])))]
            if not earlier:
                out.append(_v("retry_without_no_contact", True,
                              f"The Note {n} line says trying again after no contact, but no note up to Note {n} records a missed contact (no answer, voicemail, missed visit). Remove it or use a line that fits.", where))
        if (is_retry or is_change) and PROVISION.search(quote) and not FUTURE_OR_FOLLOWUP.search(quote):
            out.append(_v("provision_as_cue", True,
                          f"The Note {n} quote records something being provided. Providing goods, vouchers or passes is not trying again after no contact and is not a plan change. Remove it or use a line that fits.", where))

    # --- coverage
    for n, c in seen_by_note.items():
        if c > 2:
            out.append(_v("max_per_note", True, f"You used {c} Seen lines from Note {n}; use at most 2 from one note and pick from across the case.", f"Note {n}"))
    if len(idxs) >= 6 and sum(seen_by_note.values()) >= 3:
        later = idxs[len(idxs) // 2:]
        if not any(n in later for n in seen_by_note) and any(FOLLOWUP_WORD.search(notes[i]) for i in later):
            out.append(_v("early_note_bias", True,
                          f"All your Seen lines are from the first half of the case (Notes {idxs[0]}-{idxs[len(idxs) // 2 - 1]}). Include a later note (Notes {later[0]}-{later[-1]}) that shows something.", "Seen"))

    # --- Can't tell grounding
    for c in parsed["cant_tell"]:
        text, k = c["text"], c["note"]
        where = c["raw"][:70]
        quoted = re.findall(r"[“\"]([^”\"]{12,})[”\"]", text)
        if any(any(" ".join(s.split()) in " ".join(t.split()) for t in notes.values()) for s in quoted) and not GAP_WORDS.search(text):
            out.append(_v("quote_instead_of_gap", True, "A Can't tell line should say what the notes do not establish, not repeat a quote.", where))
        if k is not None:
            if k == last and LATER_WORDS.search(text):
                out.append(_v("forward_reference", True, f"Note {k} is the last note, so it cannot be silent about 'later notes'. Say what is recorded and what is not established.", where))
            mentioned = [int(m) for m in re.findall(r"\bnotes?\s*(\d+)", text, re.I)]
            if any(m > k for m in mentioned):
                out.append(_v("forward_reference", True, f"The Can't tell line for Note {k} refers to a later note; cite the later note that is silent instead.", where))
            m = re.search(r"(?:doesn'?t|does not|did not|didn'?t|no|not)\s+(?:say|mention|record|state|show|note|indicate)\s+(?:whether\s+|if\s+|that\s+)?(.+)", text, re.I)
            if m and k in notes:
                keys = _words(m.group(1))
                if len(keys) >= 2 and keys <= _words(notes[k]):
                    out.append(_v("possibly_contradicted_by_note", False,
                                  f"Note {k} may already say this (all of: {', '.join(sorted(keys))}). Check before listing it as unknown.", where))
        for item in closed_items or []:
            iw = _words(item)
            if len(iw) >= 2 and len(iw & _words(text)) >= max(2, 0.6 * len(iw)):
                out.append(_v("cant_tell_contradicts_labels", True,
                              f"A later note states the outcome of {item}, so it is not something the notes leave unclear. Remove it from Can't tell.", where))

    # --- question style
    if q:
        for rx, label in BAD_STEMS:
            if rx.search(q):
                out.append(_v("bad_question_stem", True, f"The question uses {label}. Ask about this case's open or unclear items, not how to make the client do something.", "To talk about"))
                break
        if re.search(r"(;|\band\s+(what|which|who|where|why|how)\b)", q, re.I):
            out.append(_v("question_two_parts", True, "The question has two parts. Ask one question about one idea.", "To talk about"))
        first = re.findall(r"[A-Za-z']+", q)[:1]
        if first and first[0].lower() in YES_NO_START:
            out.append(_v("question_yes_no", True, "Do not ask a yes or no question; ask an open one.", "To talk about"))
        if len(q.split()) > 30:
            out.append(_v("question_long", True, f"The question has {len(q.split())} words; keep it under 30.", "To talk about"))
    return out


def hard_violations(violations: list[dict]) -> list[dict]:
    return [v for v in violations if v["hard"]]


def feedback_text(violations: list[dict]) -> str:
    """The message sent back to the model for its one retry."""
    lines = [f"- {v['message']}" for v in hard_violations(violations)]
    return ("Your card broke these rules:\n" + "\n".join(lines) +
            "\n\nWrite the card again in exactly the same format, changing only what is needed to fix these. "
            "Keep every quote copied exactly from the notes.")
