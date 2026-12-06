#!/usr/bin/env python3
"""Prompts for every training window, for DPO candidate generation (lora_dpo/).

    python dpo_windows.py        # -> train/dpo_windows.jsonl

Every 12-note window (stride 6) of the 30 training clients in train/labels/, with the same prompt the LoRA models
were trained on (build_train.training_template). Unlike build_train.py, no window is dropped as a near-duplicate
and there is no per-client cap: DPO needs many windows to sample from, and each card is scored against its own
window's labels. Rows: {"case_id", "client", "note_idxs", "prompt", "in_sft"} (in_sft = the window is one of the
113 v2 training cards).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import json

from build_train import training_template
from common import TRAIN, load_notes, notes_block, read_jsonl, write_jsonl
from derive_case import windows


def main() -> None:
    notes_all = load_notes()
    template = training_template()
    sft = {r["case_id"] for r in read_jsonl(TRAIN / "train_style2.jsonl")}
    rows = []
    for p in sorted((TRAIN / "labels").glob("*.json")):
        c = json.loads(p.read_text())["client"]
        notes = notes_all[c]
        for k, idxs in enumerate(windows(sorted(notes))):
            case_id = f"{c}w{k}" if len(idxs) < len(notes) else str(c)
            rows.append({"case_id": case_id, "client": c, "note_idxs": idxs,
                         "prompt": template.replace("{notes}", notes_block(notes, idxs)), "in_sft": case_id in sft})
    write_jsonl(TRAIN / "dpo_windows.jsonl", rows)
    print(f"wrote train/dpo_windows.jsonl: {len(rows)} windows from {len({r['client'] for r in rows})} clients "
          f"({sum(r['in_sft'] for r in rows)} are v2 training cards)")


if __name__ == "__main__":
    main()
