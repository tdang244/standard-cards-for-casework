"""Parse the plain-text "card" the model writes and record structural checks.

No torch import, so it can be tested locally. These are recorded per output, not a score.
"""

from __future__ import annotations

import re

MAX_SEEN = 5
MAX_CANT_TELL = 4

_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.S)
_SEEN_LINE_RE = re.compile(r'^-\s*Note\s*\[?(\d+)\]?\s*:\s*[“"](.+?)[”"]\s*(?:may show\s*(.*))?$', re.S)
_NOTE_REF_RE = re.compile(r"^-\s*Note\s*\[?(\d+)\]?\s*:\s*(.*)$", re.S)


def strip_think(text: str) -> str:
    """Drop <think>...</think> (Qwen3 emits an empty one in non-thinking mode)."""
    return _THINK_RE.sub("", text).strip()


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _bullets(block: str) -> list[str]:
    """Split a section body into '- ...' items, joining wrapped continuation lines."""
    items: list[str] = []
    for line in block.splitlines():
        if not line.strip():
            continue
        if line.lstrip().startswith("-"):
            items.append(line.strip())
        elif items:
            items[-1] += " " + line.strip()
    return items


def parse_card(text: str, notes: dict[int, str] | None = None) -> dict:
    """Return sections, parsed Seen / Can't-tell lines, and structural flags."""
    text = strip_think(text)
    m = re.search(
        r"(?:Looked for:\s*(?P<looked>.*?)\n)?\s*Seen:\s*\n?(?P<seen>.*?)"
        r"\n\s*Can.t tell:\s*\n?(?P<cant>.*?)\n\s*To talk about:\s*(?P<talk>.*)\Z",
        text,
        re.S | re.I,
    )
    result: dict = {"sections_ok": False, "seen": [], "cant_tell": [], "to_talk_about": None, "looked_for": None}
    if not m:
        result.update(flags=_flags(result, text))
        return result

    result["sections_ok"] = True
    result["looked_for"] = (m.group("looked") or "").strip() or None

    for item in _bullets(m.group("seen")):
        if item.strip("- .\t").lower() == "none":  # "- None": nothing in the notes fits
            continue
        sm = _SEEN_LINE_RE.match(item)
        if sm:
            note_idx, quote, shown = int(sm.group(1)), sm.group(2).strip(), (sm.group(3) or "").strip()
            entry = {"note": note_idx, "quote": quote, "shows": shown, "raw": item}
            if notes is not None:
                src = notes.get(note_idx)
                entry["note_exists"] = src is not None
                entry["quote_exact"] = src is not None and quote in src
                entry["quote_exact_ignoring_case_and_space"] = (
                    src is not None and _norm(quote).lower() in _norm(src).lower()
                )
            result["seen"].append(entry)
        else:
            result["seen"].append({"note": None, "quote": None, "shows": None, "raw": item, "unparsed": True})

    for item in _bullets(m.group("cant")):
        nm = _NOTE_REF_RE.match(item)
        result["cant_tell"].append(
            {"note": int(nm.group(1)) if nm else None, "text": (nm.group(2) if nm else item.lstrip("- ")).strip(), "raw": item}
        )

    talk = m.group("talk").strip()
    result["to_talk_about"] = talk or None
    result["flags"] = _flags(result, text)
    return result


def _flags(result: dict, text: str) -> dict:
    talk = result["to_talk_about"] or ""
    seen = result["seen"]
    parsed_seen = [s for s in seen if not s.get("unparsed")]
    return {
        "sections_ok": result["sections_ok"],
        "n_seen": len(seen),
        "n_cant_tell": len(result["cant_tell"]),
        "seen_within_cap": len(seen) <= MAX_SEEN,
        "cant_tell_within_cap": len(result["cant_tell"]) <= MAX_CANT_TELL,
        "one_to_talk_about": len(re.findall(r"To talk about:", text, re.I)) == 1,
        "question_is_single": talk.count("?") <= 1,
        "all_seen_lines_parsed": len(parsed_seen) == len(seen),
        # only present when `notes` was passed in:
        "all_quotes_exact": (
            all(s.get("quote_exact") for s in parsed_seen)
            if parsed_seen and "quote_exact" in parsed_seen[0]
            else None
        ),
    }
