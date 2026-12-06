#!/usr/bin/env python3
"""Check that every example quote in data_pipeline/codebook_standard6.md is copied exactly from the note it cites.

    python test_codebook.py

An example looks like: Client 24 [16]: "I scheduled a housing tour for Thursday at 230pm". Every quoted phrase after
a 'Client C [N]' reference (up to the next reference) must appear in note N of client C; '[N] "..."' inside the same
line switches the note.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import re
import sys

from common import DATA_PIPELINE, load_notes, quote_in

REF = re.compile(r"Client (\d+) \[(\d+)\]|(?<![\w\]])\[(\d+)\]")
QUOTE = re.compile(r'"([^"]{6,})"')


def main() -> None:
    notes = load_notes()
    text = (DATA_PIPELINE / "codebook_standard6.md").read_text(encoding="utf-8")
    checked, bad = 0, []
    for line in text.splitlines():
        if "Client " not in line:
            continue
        client = note = None
        pos = 0
        tokens = sorted([(m.start(), "ref", m) for m in REF.finditer(line)] + [(m.start(), "q", m) for m in QUOTE.finditer(line)],
                        key=lambda t: t[0])
        for _, kind, m in tokens:
            if kind == "ref":
                if m.group(1):
                    client, note = int(m.group(1)), int(m.group(2))
                elif client is not None:
                    note = int(m.group(3))
            elif client is not None:
                checked += 1
                if not quote_in(m.group(1), notes.get(client, {}).get(note, "")):
                    bad.append(f"Client {client} [{note}]: \"{m.group(1)}\"")
    for b in bad:
        print("NOT VERBATIM:", b)
    print(f"checked {checked} example quotes: {'OK' if not bad else str(len(bad)) + ' problems'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
