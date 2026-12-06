#!/usr/bin/env python3
"""Splits for Standard 6: test and dev cases carried over unchanged from v1, every other usable client goes to train.

    python select_splits.py      # writes data_pipeline/splits.json, test/test_cases.jsonl, dev/dev_cases.jsonl, train/train_clients.txt

Test (26 cases, 22 clients) and dev (10 cases, 10 clients) are copied byte for byte from v1/test_set; the script
fails if a copy differs. Train = v1 silver pool + calibration clients + spares (117, 122) + the 1-2-note clients that
fed the retired all-12 slice. Pilot clients (33, 10, 59) and prompt-example clients (7, 13, 126, 112, 105) are in no
split. Windows from one client stay in one split; bootstrap over clients.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import hashlib
import json
import shutil

from common import DEV, PILOT, PROMPT_EXAMPLES, SPLITS, TEST, TRAIN, V1, load_notes


def sha(p) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    if SPLITS.exists() and "extension" in json.loads(SPLITS.read_text()):
        raise SystemExit("splits.json was extended after this script ran (see 'extension' in splits.json); re-running this would undo that. Not run.")
    old = json.loads((V1 / "test_set" / "splits.json").read_text())
    notes = load_notes()
    held = PILOT | PROMPT_EXAMPLES
    calibration = sorted(set(old["excluded_clients"]) - held)
    train = sorted(set(old["silver_pool_clients"]) | set(calibration) | set(old["spare_clients"]) | set(old["short_test_clients"]))
    groups = {
        "test_clients": sorted(old["test_clients"]),
        "dev_clients": sorted(old["dev_clients"]),
        "train_clients": train,
        "held_out_clients": sorted(held),
    }
    every = set().union(*map(set, groups.values()))
    assert every == set(notes), f"clients not covered: {sorted(set(notes) - every)}"
    names = list(groups)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not set(groups[a]) & set(groups[b]), (a, b)

    for src, dst in [("test_cases.jsonl", TEST), ("dev_cases.jsonl", DEV)]:
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(V1 / "test_set" / src, dst / src)
        assert sha(V1 / "test_set" / src) == sha(dst / src)
    TRAIN.mkdir(parents=True, exist_ok=True)
    (TRAIN / "train_clients.txt").write_text("\n".join(map(str, train)) + "\n")

    sizes = {k: sum(len(notes[c]) for c in v) for k, v in groups.items()}
    out = {
        "note": "v2 (Standard 6 only). Test/dev cases identical to v1/test_set. Train = v1 silver pool + calibration + spares + 1-2-note clients.",
        **groups,
        "train_sources": {"silver_pool": sorted(old["silver_pool_clients"]), "calibration": calibration,
                          "spares": sorted(old["spare_clients"]), "short": sorted(old["short_test_clients"])},
        "cases": old["cases"],
    }
    SPLITS.write_text(json.dumps(out, indent=1) + "\n")
    for k, v in groups.items():
        print(f"{k}: {len(v)} clients, {sizes[k]} notes")
    print("wrote", SPLITS)


if __name__ == "__main__":
    main()
