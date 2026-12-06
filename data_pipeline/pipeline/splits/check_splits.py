#!/usr/bin/env python3
"""Leak check: fails if any note of a test or dev client shows up where it should not. Standard library only.

    python check_splits.py [extra files or folders ...]

Always checks:
  1. the client groups in data_pipeline/splits.json are pairwise disjoint and cover every client;
  2. test/dev cases only use test/dev clients;
  3. no note text of any test or dev client (all their notes, not only the case notes) appears in the baseline
     prompts, the drafting prompt, the codebook, or any file under data_pipeline/train/;
  4. no row under data_pipeline/train/ has a test or dev client in a "client" field.
Extra paths (for example the LoRA jsonl on TACC) are scanned the same way. Run it before every training job.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import csv
import json
import sys
from pathlib import Path

from common import BASELINE, DEV, PIPELINE, SPLITS, TEST, TRAIN, DATA_PIPELINE, load_notes, norm, read_jsonl

SCAN_SUFFIXES = {".jsonl", ".json", ".csv", ".txt", ".md"}


def strings_in(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in strings_in(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in strings_in(v)]
    return []


def file_parts(path: Path) -> tuple[str, list]:
    """Normalized text (raw + decoded JSON/CSV strings) and the parsed JSON objects, if any."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    parts, objs = [raw], []
    if path.suffix == ".jsonl":
        for line in raw.splitlines():
            try:
                objs.append(json.loads(line))
            except ValueError:
                pass
    elif path.suffix == ".json":
        try:
            objs.append(json.loads(raw))
        except ValueError:
            pass
    elif path.suffix == ".csv":
        csv.field_size_limit(sys.maxsize)
        parts += [cell for row in csv.reader(raw.splitlines(keepends=True)) for cell in row]
    for o in objs:
        parts += strings_in(o)
    return norm(" \n ".join(parts)), objs


def client_fields(obj) -> list:
    if isinstance(obj, dict):
        return ([obj["client"]] if "client" in obj else []) + [c for v in obj.values() for c in client_fields(v)]
    if isinstance(obj, list):
        return [c for v in obj for c in client_fields(v)]
    return []


def expand(paths) -> list[Path]:
    out = []
    for p in paths:
        p = Path(p)
        out += sorted(q for q in p.rglob("*") if q.is_file() and q.suffix in SCAN_SUFFIXES) if p.is_dir() else [p]
    return out


def main() -> None:
    splits = json.loads(SPLITS.read_text())
    groups = {k: set(v) for k, v in splits.items() if k.endswith("_clients")}
    notes = load_notes()
    errs: list[str] = []
    names = list(groups)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if groups[a] & groups[b]:
                errs.append(f"{a} and {b} overlap: {sorted(groups[a] & groups[b])}")
    if set().union(*groups.values()) != set(notes):
        errs.append(f"clients in no group: {sorted(set(notes) - set().union(*groups.values()))}")

    for split, folder in (("test", TEST), ("dev", DEV)):
        for c in read_jsonl(folder / f"{split}_cases.jsonl"):
            if c["client"] not in groups[f"{split}_clients"]:
                errs.append(f"{split} case {c['case_id']} uses client {c['client']} outside {split}_clients")

    held = groups["test_clients"] | groups["dev_clients"]
    held_notes = {}
    for c in held:
        for i, t in notes[c].items():
            if len(t) >= 40:  # very short notes ("LVM.") are not distinctive
                held_notes[t] = f"client {c} note {i}"
    scan = sorted((BASELINE / "prompts").glob("*.txt")) + sorted((BASELINE / "prompts" / "drafts").glob("*.txt"))
    scan += [p for p in (PIPELINE / "prompts" / "draft_prompt.md", DATA_PIPELINE / "codebook_standard6.md") if p.exists()]
    scan += expand([TRAIN]) + expand(sys.argv[1:])
    for path in scan:
        text, objs = file_parts(path)
        hits = [w for t, w in held_notes.items() if t in text]
        rel = path.relative_to(DATA_PIPELINE.parent) if path.is_relative_to(DATA_PIPELINE.parent) else path
        if hits:
            errs.append(f"{rel}: contains {len(hits)} held-out notes, e.g. {hits[0]}")
        bad = {c for o in objs for c in client_fields(o) if str(c).isdigit() and int(c) in held}
        if bad:
            errs.append(f"{rel}: rows for test/dev clients {sorted(bad)}")
    print(f"scanned {len(scan)} files against {len(held_notes)} notes of {len(held)} test/dev clients")
    for e in errs:
        print("LEAK:", e)
    print("OK" if not errs else f"{len(errs)} problems")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
