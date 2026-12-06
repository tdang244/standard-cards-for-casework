"""Shared paths, cue names and small helpers for the Standard 6 data pipeline. Standard library only (Python 3.9+)."""

from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent
DATA_PIPELINE = PIPELINE.parent
PROJECT = DATA_PIPELINE.parent  # repository root
NOTES_CSV = PROJECT / "synthetic_notes.csv"
MODELS = PROJECT / os.environ.get("MODEL_DIR", "Qwen3-8B")  # set MODEL_DIR=Qwen3-32B to work on the 32B folder
BASELINE = MODELS / "baseline"
V1 = PROJECT / "v1"
TRAIN, DEV, TEST = DATA_PIPELINE / "train", DATA_PIPELINE / "dev", DATA_PIPELINE / "test"
SPLITS = DATA_PIPELINE / "splits.json"

sys.path.insert(0, str(BASELINE))  # card_parser.py, rule_checker.py
for _group in sorted(PIPELINE.iterdir()):  # scripts import each other across the group folders
    if _group.is_dir() and not _group.name.startswith(("_", ".")) and str(_group) not in sys.path:
        sys.path.append(str(_group))

STANDARD = ("The social work case manager shall collaborate with clients to plan, implement, monitor, and amend "
            "individualized services that promote clients' strengths, advance clients' well-being, and help clients "
            "achieve their goals. Case management service plans shall be based on meaningful assessments and shall "
            "have specific, attainable, measurable objectives.")

# Cue number -> (name in the codebook, phrase used in the card's "Looked for" line)
CUES = {
    1: ("Sets a next step or appointment", "setting next steps"),
    2: ("Checks on an earlier referral, application, or plan", "following up on earlier work"),
    3: ("Tries again after no contact", "trying again after no contact"),
    4: ("Changes the plan when the client's situation changes", "adapting plans when circumstances change"),
    5: ("Plans with the client", "planning with the client"),
    6: ("Says who does what", "saying who does what"),
}
LOOKED_FOR = ("Looked for: setting next steps, following up on earlier work, trying again after no contact, "
              "adapting plans when circumstances change, planning with the client, and saying who does what")
STRENGTHS = ("clear", "borderline")
STAGES = ("status", "done", "outcome")
LINKS = ("explicit", "unclear")
LOOP_TYPES = ("appointment", "referral", "application", "document", "request", "call_back", "client_step",
              "crisis_response", "other")

# Clients kept out of every split: the pilot, and clients shown as examples in any baseline prompt.
PILOT = {33, 10, 59}
PROMPT_EXAMPLES = {7, 13, 126, 10, 112, 105}


def norm(s: str) -> str:
    return " ".join(s.split())


def load_notes() -> dict[int, dict[int, str]]:
    """{client: {note_idx: text}} with whitespace collapsed, as in the prompts."""
    csv.field_size_limit(sys.maxsize)
    out: dict[int, dict[int, str]] = {}
    with open(NOTES_CSV, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(int(r["folder_id"]), {})[int(r["note_idx"])] = norm(r["text"])
    return out


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def notes_block(notes: dict[int, str], idxs=None) -> str:
    return "\n".join(f"[{i}] {notes[i]}" for i in (idxs if idxs is not None else sorted(notes)))


def quote_in(quote: str, text: str) -> bool:
    """Exact match after collapsing whitespace, the same test card_parser uses for Seen quotes."""
    q = norm(quote)
    return bool(q) and q in norm(text)


def notes_mentioned(text: str) -> list[int]:
    """Note numbers referred to in a line: 'Note 3', 'Notes 3 and 4', 'Notes 3, 4 and 6'."""
    out: list[int] = []
    for m in re.finditer(r"\bNotes?\s+(\d+(?:\s*(?:,|and)\s*\d+)*)", text):
        out += [int(n) for n in re.findall(r"\d+", m.group(1))]
    return out
