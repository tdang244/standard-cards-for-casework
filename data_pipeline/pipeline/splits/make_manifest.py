#!/usr/bin/env python3
"""Lock the test and dev inputs: write data_pipeline/test/MANIFEST.json with SHA-256 hashes. Standard library only.

    python make_manifest.py --note "why"     # (re)lock now; the previous hashes are kept in `history`
    python make_manifest.py --verify         # fail if any locked file changed

Hashes data_pipeline/splits.json, test/test_cases.jsonl, dev/dev_cases.jsonl and every file in test/ and dev/ drafts (Sonnet and
Opus), merged, reviewed, keys and gold that exists. Re-lock only on purpose and say why in --note.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import datetime
import hashlib
import json
import sys

from common import DEV, SPLITS, TEST, DATA_PIPELINE

MANIFEST = TEST / "MANIFEST.json"


def current() -> dict[str, str]:
    files = [SPLITS, TEST / "test_cases.jsonl", DEV / "dev_cases.jsonl"]
    for folder in (TEST / "drafts", TEST / "merged", TEST / "reviewed", TEST / "resolved", TEST / "keys", TEST / "gold",
                   DEV / "drafts", DEV / "merged", DEV / "reviewed", DEV / "resolved", DEV / "keys", DEV / "gold"):
        if folder.exists():
            files += sorted(p for p in folder.rglob("*") if p.is_file() and p.name != ".DS_Store")
    return {str(p.relative_to(DATA_PIPELINE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--note", default="initial v2 lock (before drafting and annotation)")
    a = ap.parse_args()
    now = current()
    if a.verify:
        old = json.loads(MANIFEST.read_text())["files"]
        bad = [f for f in old if now.get(f) != old[f]]
        for f in bad:
            print("CHANGED or MISSING:", f)
        for f in (f for f in now if f not in old):
            print("not in manifest (added since the lock):", f)
        print("OK: all locked files unchanged" if not bad else f"{len(bad)} files differ from the manifest")
        sys.exit(1 if bad else 0)
    history = []
    if MANIFEST.exists():
        prev = json.loads(MANIFEST.read_text())
        history = prev.get("history", []) + [{k: prev[k] for k in ("date", "note", "files")}]
    MANIFEST.write_text(json.dumps({"date": datetime.date.today().isoformat(), "note": a.note, "files": now,
                                    "history": history}, indent=1) + "\n")
    print(f"wrote {MANIFEST.relative_to(DATA_PIPELINE)}: {len(now)} files")


if __name__ == "__main__":
    main()
