#!/usr/bin/env python3
"""Build the pilot case file: one JSON line per client (folder), notes ordered by note_idx.

Runs locally with the standard library only. Usage:
    python make_cases.py                          # clients 33 10 59 -> data/pilot_cases.jsonl
    python make_cases.py --clients 33 10 --output data/two.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=HERE.parent.parent / "synthetic_notes.csv")
    ap.add_argument("--clients", type=int, nargs="+", default=[33, 10, 59])
    ap.add_argument("--output", type=Path, default=HERE / "data" / "pilot_cases.jsonl")
    args = ap.parse_args()

    csv.field_size_limit(sys.maxsize)  # a few notes run past the default 128 KB field limit
    by_client: dict[int, list[dict]] = {c: [] for c in args.clients}
    with open(args.csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cid = int(row["folder_id"])
            if cid in by_client:
                by_client[cid].append({"note_idx": int(row["note_idx"]), "text": row["text"]})

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as out:
        for cid in args.clients:
            notes = sorted(by_client[cid], key=lambda n: n["note_idx"])
            if not notes:
                raise SystemExit(f"client {cid} not found in {args.csv}")
            idxs = [n["note_idx"] for n in notes]
            if idxs != list(range(len(idxs))):
                print(f"warning: client {cid} note_idx is not 0..n-1: {idxs}", file=sys.stderr)
            out.write(json.dumps({"case_id": str(cid), "notes": notes}, ensure_ascii=False) + "\n")
            print(f"client {cid}: {len(notes)} notes, {sum(len(n['text'].split()) for n in notes)} words")
    print("wrote", args.output)


if __name__ == "__main__":
    main()
