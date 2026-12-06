#!/usr/bin/env python3
"""Turn the drafts into one label per unit and sort each item into a tier. No model calls.

    python merge_drafts.py --split train [--clients 52 53 | --clients-file ../train/batch1_clients.txt]
    python merge_drafts.py --split dev

Units: a training client (its chunk drafts are assembled first) or a dev/test case. Every drafted span and loop is
an item with a tier:
  single   passes auto_checks -> accepted (then reviewed by Opus in review_opus.py)
  review   fails a check -> the review queue, with the check codes in `why`
repair_review.py then settles most review items: `repaired` (quote fixed and verified) or `dropped` (a codebook rule).
Writes data_pipeline/<split>/merged/<unit>.json with the items and the provisional label (every item except failing ones).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import re
from collections import defaultdict

from auto_checks import check_label, failing_refs
from common import DATA_PIPELINE, load_notes, read_jsonl
from draft_labels import CHUNK, DRAFTS, read_clients_file


def _toks(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9\[\]]+", s.lower()))


def overlap(a: str, b: str) -> bool:
    """Two quotes (or item names) refer to the same thing: one contains the other, or half their words are shared."""
    if a in b or b in a:
        return True
    ta, tb = _toks(a), _toks(b)
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.5


def assemble(unit_id: str, drafts: list[dict]) -> dict:
    """Join a training client's chunk drafts (or take a case draft as is): keep only spans and loop openings in
    TARGET notes, and events after the opening inside the notes the drafter saw."""
    spans, loops = [], []
    for d in sorted(drafts, key=lambda d: d["target"][0]):
        target, seen = set(d["target"]), set(d["target"]) | set(d["later"])
        spans += [s for s in d["labels"]["spans"] if s["note_idx"] in target]
        for lp in d["labels"]["loops"]:
            if lp["opened_note"] in target:
                ev = [e for e in lp["events"] if e["note_idx"] in seen and e["note_idx"] > lp["opened_note"]]
                loops.append({**lp, "events": ev})
    return {"unit_id": unit_id, "client": drafts[0]["client"], "spans": spans, "loops": loops}


def load_drafts(split: str) -> dict[str, dict]:
    """{unit: assembled label}. A training client drafted with two chunk sizes uses one complete set of chunks."""
    by_unit: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for p in sorted((DATA_PIPELINE / split / "drafts" / DRAFTS).glob("*.json")):
        d = json.loads(p.read_text())
        size = re.search(r"k(\d+)c\d+$", d["unit_id"])
        by_unit[str(d["client"]) if split == "train" else d["unit_id"]][size.group(1) if size else str(CHUNK)].append(d)
    out = {}
    for unit, sets in by_unit.items():
        def covered(ds):
            return {n for d in ds for n in d["target"]}
        best = max(sets.values(), key=lambda ds: (len(covered(ds)), len(ds) and ds[0]["unit_id"].count("k") == 0))
        out[unit] = {**assemble(unit, best), "covered": sorted(covered(best))}
    return out


def make_items(label: dict, notes: dict[int, str], last: int) -> list[dict]:
    issues = check_label(label, notes, last)
    bad = failing_refs(issues)
    why = defaultdict(list)
    for x in issues:
        if x["fail"]:
            ref = x["ref"] if x["ref"][0] != "event" else ("loop", x["ref"][1])
            why[ref].append(x["code"])
    items = []
    for kind, key in (("span", "spans"), ("loop", "loops")):
        for i, v in enumerate(label[key]):
            ref = (kind, i)
            items.append({"id": f"{kind[0]}{i}", "kind": kind, "version": v,
                          "note_idx": v["note_idx"] if kind == "span" else v["opened_note"],
                          "tier": "review" if ref in bad else "single", "why": ", ".join(sorted(set(why[ref])))})
    return items


def chosen(it: dict) -> dict | None:
    """The version an item resolves to before human review: passing and auto-repaired items; failing and
    rule-dropped items are left out (a reviewer can still keep a failing one)."""
    return dict(it["version"]) if it["tier"] in ("single", "repaired") else None


def provisional_label(unit: str, client: int, items: list[dict]) -> dict:
    spans, loops = [], []
    for it in items:
        v = chosen(it)
        if v:
            (spans if it["kind"] == "span" else loops).append(v)
    loops.sort(key=lambda l: l["opened_note"])
    for k, lp in enumerate(loops):
        lp["loop_id"] = f"L{k + 1}"
    return {"unit_id": unit, "client": client, "spans": sorted(spans, key=lambda s: (s["note_idx"], s["cue"])), "loops": loops}


def unit_notes(split: str, unit: str, client: int, all_notes) -> dict[int, str]:
    if split == "train":
        return all_notes[client]
    case = next(c for c in read_jsonl(DATA_PIPELINE / split / f"{split}_cases.jsonl") if c["case_id"] == unit)
    return {n["note_idx"]: all_notes[client][n["note_idx"]] for n in case["notes"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--clients", nargs="+", type=int, default=None)
    ap.add_argument("--clients-file", default=None)
    a = ap.parse_args()
    if a.clients_file:
        a.clients = (a.clients or []) + read_clients_file(a.clients_file)
    all_notes = load_notes()
    drafts = load_drafts(a.split)
    out_dir = DATA_PIPELINE / a.split / "merged"
    out_dir.mkdir(parents=True, exist_ok=True)
    total = defaultdict(int)
    for unit in sorted(drafts, key=lambda u: (len(u), u)):
        label = drafts[unit]
        if a.clients and label["client"] not in a.clients:
            continue
        notes = unit_notes(a.split, unit, label["client"], all_notes)
        items = make_items(label, notes, max(notes))
        prov = provisional_label(unit, label["client"], items)
        (out_dir / f"{unit}.json").write_text(json.dumps({"unit_id": unit, "client": label["client"], "split": a.split,
                                                          "items": items, "label": prov}, indent=1, ensure_ascii=False))
        n_rev = sum(it["tier"] == "review" for it in items)
        total["items"] += len(items)
        total["review"] += n_rev
        print(f"{unit}: {len(items)} items, {n_rev} fail a check")
    if total["items"]:
        print(f"TOTAL {total['items']} items, {total['review']} to review ({100 * total['review'] / total['items']:.1f}%)")
    if a.clients and a.split == "train":
        missing = sorted(c for c in set(a.clients) if str(c) not in drafts)
        if missing:
            print("clients with no drafts yet:", missing)
        short = [c for c in set(a.clients) if str(c) in drafts and len(drafts[str(c)]["covered"]) < len(all_notes[c])]
        if short:
            print("clients with some chunks not drafted yet (re-run draft_labels.py):", sorted(short))


if __name__ == "__main__":
    main()
