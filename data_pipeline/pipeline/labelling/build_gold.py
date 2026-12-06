#!/usr/bin/env python3
"""Write the dev/test answer-key labels: <split>/gold/<case_id>.json (same schema as the training labels).

    python build_gold.py --split dev
    python build_gold.py --split test --claude-key      # then: python make_manifest.py --note "test gold"

Gold = the Opus-reviewed labels (<split>/resolved if the tie-break ran, else <split>/reviewed). There was no human
check, so the key is Claude-made: the same model family drafts, reviews and settles it (see the report). The test key
needs --claude-key as an explicit reminder of that.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json

from common import DATA_PIPELINE


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--claude-key", action="store_true",
                    help="needed with --split test: the test key is Claude-made, with no human check")
    a = ap.parse_args()
    if a.split == "test" and not a.claude_key:
        raise SystemExit("the test key is made from the model review and has no human check; pass --claude-key to confirm")
    gold = DATA_PIPELINE / a.split / "gold"
    gold.mkdir(parents=True, exist_ok=True)
    src = "resolved" if (DATA_PIPELINE / a.split / "resolved").exists() else "reviewed"
    revs = sorted((DATA_PIPELINE / a.split / src).glob("*.json"))
    for p in revs:
        r = json.loads(p.read_text())
        (gold / p.name).write_text(json.dumps(
            {"unit_id": r["case_id"], "split": a.split, "source": "opus_tiebreak" if src == "resolved" else "opus_review",
             "adjudicated": False, "human_checked": False, "prefilled_from_draft": True,
             **{k: v for k, v in r["label"].items() if k != "unit_id"}}, indent=1, ensure_ascii=False))
    print(f"wrote {len(revs)} {a.split} gold files from the Opus-reviewed labels (no human check)")


if __name__ == "__main__":
    main()
