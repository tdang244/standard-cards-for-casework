#!/usr/bin/env python3
"""Build the training and dev data for the extract-then-render model (lora_extract/): notes -> item list.

    python build_extract.py          # -> ../../Qwen3-8B/lora_extract/data/{train,dev}.jsonl

Same labels, windows and missed-contact cache as the v2 cards (build_train.py --style 2), but the target is the
list of evidence and items of the window (extract_format.serialize of derive_case.derive), not the card. Every
training window is used (173; the v2 card set dropped near-duplicate cards and capped each client at 10, which
was about repeated cards, not repeated item lists). Each row also keeps the v2 card the list renders to, and the
script checks that rendering the target gives exactly that card.

Rows: {"case_id", "client", "note_idxs", "prompt", "card" (the item list: train_lora.py trains on "card"),
"gold_card", "n_crisis"}.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import json
from pathlib import Path

from common import DEV, MODELS, TRAIN, load_notes, notes_block, read_jsonl, write_jsonl
from derive_case import derive, windows
from extract_format import serialize, to_card
from missed_contact import load as load_missed
from render_card import render

ROOT = MODELS  # Qwen3-8B, or Qwen3-32B when MODEL_DIR=Qwen3-32B is set
OUT = ROOT / "lora_extract" / "data"
PROMPT = ROOT / "lora_extract" / "prompts" / "extract.txt"


def row(lab: dict, idxs: list[int], notes: dict[int, str], case_id: str, split: str, template: str) -> dict:
    mc = load_missed(split, lab["client"])
    case = derive(lab, idxs, notes, case_id, sorted(mc) if mc is not None else None)
    target = serialize(case)
    card, info = render(case, notes, 2)
    back, _ = to_card(target, notes, idxs, case_id, lab["client"])
    assert back == card, f"{case_id}: the item list does not render back to the card"
    return {"case_id": case_id, "client": lab["client"], "note_idxs": idxs,
            "prompt": template.replace("{notes}", notes_block(notes, idxs)), "card": target, "gold_card": card,
            "hard_violations": info["hard_violations"],
            "n_crisis": sum(lp["type"] == "crisis_response" for lp in case["loops"])}


def main() -> None:
    template = PROMPT.read_text(encoding="utf-8")
    assert template.count("{notes}") == 1
    notes_all = load_notes()
    train = []
    for p in sorted((TRAIN / "labels").glob("*.json")):
        lab = json.loads(p.read_text())
        notes = notes_all[lab["client"]]
        for k, idxs in enumerate(windows(sorted(notes))):
            case_id = f"{lab['client']}w{k}" if len(idxs) < len(notes) else str(lab["client"])
            train.append(row(lab, idxs, notes, case_id, "train", template))
    dev = []
    for case in read_jsonl(DEV / "dev_cases.jsonl"):
        lab = json.loads((DEV / "gold" / f"{case['case_id']}.json").read_text())
        notes = notes_all[case["client"]]
        idxs = [n["note_idx"] for n in case["notes"]]
        # run_baseline.py builds the eval prompt from dev_cases.jsonl: it must see the same note text
        assert all(" ".join(n["text"].split()) == notes[n["note_idx"]] for n in case["notes"]), case["case_id"]
        dev.append(row(lab, idxs, notes, case["case_id"], "dev", template))
    OUT.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUT / "train.jsonl", train)
    write_jsonl(OUT / "dev.jsonl", dev)
    for name, rows in (("train", train), ("dev", dev)):
        print(f"{name}: {len(rows)} rows from {len({r['client'] for r in rows})} clients; "
              f"{sum(r['n_crisis'] > 0 for r in rows)} with a crisis item; "
              f"{sum(bool(r['hard_violations']) for r in rows)} whose card breaks a hard rule; "
              f"every item list renders back to its card")


if __name__ == "__main__":
    main()
