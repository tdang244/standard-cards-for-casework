#!/usr/bin/env python3
"""Merge loops that are the same item opened twice (audit 4: 113 L7/L9, 121 L11/L13).

    python merge_dup_loops.py --split train            # ask Opus about each candidate pair (resumable)
    python merge_dup_loops.py --split train --apply    # merge the pairs judged the same item
    python merge_dup_loops.py --split dev [--apply]

Candidates are pairs of loops in one label file that share an event (same note and quote), or where one loop's
opening is an event on the other. Most such pairs are different items mentioned in one sentence, so Opus judges
each pair. For a pair judged the same item, the earlier loop is kept; the later loop's opening becomes an event on
it (if it comes after the keeper's opening) and its events are added; the later loop is removed. A merged loop
that fails auto_checks is not applied. Human overrides are applied afterwards. Labels before the merge are kept in
<labels|gold>_pre_merge/. Raw answers: <split>/merge_dup/<file>.json; log: <split>/merge_dup_log.md.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import shutil
from concurrent.futures import ThreadPoolExecutor

from auto_checks import check_label
from common import DATA_PIPELINE, load_notes
from draft_labels import call_claude, read_clients_file, units
from missed_contact import load as load_missed
from sweep_opus import apply_overrides, label_dir, label_path

MODEL, EFFORT = "claude-opus-5-5", "medium"
SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["pairs"],
    "properties": {"pairs": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["pair", "same_item", "stage", "reason"],
        "properties": {"pair": {"type": "integer"}, "same_item": {"type": "boolean"},
                       "stage": {"type": "string", "enum": ["status", "done", "outcome"]},
                       "reason": {"type": "string"}}}}}})

PROMPT = """You are checking open "loops" in labels on homeless-services case notes (NASW Standard 6). A loop is one item the worker started or left pending (a referral, an application, an appointment, a request, a step assigned to someone, a crisis response); later notes that mention the SAME item are events on that loop. An annotator may have opened the same item twice. Below are pairs of loops that share a later mention, or where one loop's opening is a mention of the other.

For each pair decide `same_item`: true only if both loops are clearly the same concrete item (the same application, the same referral, the same appointment, the same documents to bring), so the second is a repeat or an update of the first. False if they are different items that happen to be mentioned in one sentence or one visit (an ID request and a housing application; a referral and the appointment it produced; the clinic visit and the bus pass to get there; two different applications), or if it is unclear. When in doubt, false.
`stage` (used only when true): how the second loop's opening sentence relates to the first item: "status" (still pending or waiting), "done" (an action on it happened, result not stated), or "outcome" (its result is stated).
`reason`: one short sentence.

=== NOTES (only the notes these loops mention) ===
{notes}

=== PAIRS ===
{pairs}
"""


def candidates(loops: list[dict]) -> list[tuple[int, int]]:
    out = []
    for i, a in enumerate(loops):
        for j in range(i + 1, len(loops)):
            b = loops[j]
            ea = {(e["note_idx"], e["quote"]) for e in a["events"]}
            eb = {(e["note_idx"], e["quote"]) for e in b["events"]}
            if ea & eb or (b["opened_note"], b["opened_quote"]) in ea or (a["opened_note"], a["opened_quote"]) in eb:
                out.append((i, j))
    return out


def show(lp: dict) -> str:
    ev = "; ".join(f'Note {e["note_idx"]} "{e["quote"]}"' for e in lp["events"]) or "none"
    return f'{lp["loop_id"]} "{lp["item"]}" ({lp["type"]}), opened Note {lp["opened_note"]}: "{lp["opened_quote"]}"; later mentions: {ev}'


def files(split: str) -> dict:
    """{label path: (client, last note for the record)}"""
    clients = read_clients_file(DATA_PIPELINE / "train" / "batch1_clients.txt") if split == "train" else None
    out = {}
    for u in units(split, clients):
        p = label_path(split, u)
        if p.exists():
            out[p] = (u["client"], u["record_last"])
    return out


def merge(label: dict, pairs: list[tuple[int, int]], answers: list[dict], notes, last, missed):
    loops = [dict(lp, events=list(lp["events"])) for lp in label["loops"]]
    log, gone = [], set()
    by = {a["pair"]: a for a in answers}
    for k, (i, j) in enumerate(pairs):
        a = by.get(k)
        if not a or not a["same_item"] or i in gone or j in gone:
            continue
        keep, drop = loops[i], loops[j]
        if drop["opened_note"] < keep["opened_note"]:
            keep, drop, i, j = drop, keep, j, i
        new = dict(keep, events=list(keep["events"]))
        have = {(e["note_idx"], e["quote"]) for e in new["events"]}
        add = []
        if drop["opened_note"] > keep["opened_note"]:
            add.append({"note_idx": drop["opened_note"], "quote": drop["opened_quote"], "stage": a["stage"],
                        "link": "explicit", "recorded": drop["recorded"]})
        add += [e for e in drop["events"] if e["note_idx"] > keep["opened_note"]]
        for e in add:
            if (e["note_idx"], e["quote"]) not in have:
                new["events"].append(e)
                have.add((e["note_idx"], e["quote"]))
        new["events"].sort(key=lambda e: e["note_idx"])
        fails = [x["code"] for x in check_label({"spans": [], "loops": [new]}, notes, last, missed) if x["fail"]]
        log.append({"keep": keep["loop_id"], "drop": drop["loop_id"], "item": f'{keep["item"]} / {drop["item"]}',
                    "reason": a["reason"], "rejected": ", ".join(fails) or None})
        if not fails:
            loops[i] = new
            gone.add(j)
    label = dict(label, loops=[lp for k, lp in enumerate(loops) if k not in gone])
    return label, log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    notes_all = load_notes()
    fs = files(a.split)
    raw_dir = DATA_PIPELINE / a.split / "merge_dup"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pre_dir = label_dir(a.split).parent / (label_dir(a.split).name + "_pre_merge")

    def source(p):
        q = pre_dir / p.name
        return json.loads((q if q.exists() else p).read_text())

    if not a.apply:
        todo = []
        for p, (c, last) in fs.items():
            lab = source(p)
            pairs = candidates(lab["loops"])
            if pairs and not (raw_dir / p.name).exists():
                todo.append((p, c, lab, pairs))
        print(f"{a.split}: {len(todo)} files, {sum(len(t[3]) for t in todo)} pairs", flush=True)

        def work(t):
            p, c, lab, pairs = t
            L = lab["loops"]
            idx = sorted({n for i, j in pairs for lp in (L[i], L[j]) for n in [lp["opened_note"]] + [e["note_idx"] for e in lp["events"]]})
            notes = "\n".join(f"[{n}] {notes_all[c][n]}" for n in idx)
            ptxt = "\n\n".join(f"Pair {k}:\n  A: {show(L[i])}\n  B: {show(L[j])}" for k, (i, j) in enumerate(pairs))
            r = call_claude(PROMPT.replace("{notes}", notes).replace("{pairs}", ptxt), MODEL, SCHEMA, EFFORT)
            if "error" in r:
                r = call_claude(PROMPT.replace("{notes}", notes).replace("{pairs}", ptxt), MODEL, SCHEMA, EFFORT)
            if "error" in r:
                return f"{p.stem}: ERROR {r['error'][:200]}"
            (raw_dir / p.name).write_text(json.dumps({"pairs": [[L[i]["loop_id"], L[j]["loop_id"]] for i, j in pairs],
                                                      "answers": r["labels"]["pairs"], "cost_usd": r.get("cost_usd")}, indent=1))
            same = sum(x["same_item"] for x in r["labels"]["pairs"])
            return f"{p.stem}: {same} of {len(pairs)} same, ${r.get('cost_usd') or 0:.2f}"

        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for msg in ex.map(work, todo):
                print(msg, flush=True)
        return

    pre_dir.mkdir(exist_ok=True)
    lines, n_ok, n_bad, missing = [], 0, 0, []
    for p, (c, last) in fs.items():
        lab = source(p)
        pairs = candidates(lab["loops"])
        if not pairs:
            continue
        rp = raw_dir / p.name
        if not rp.exists():
            missing.append(p.stem)
            continue
        raw = json.loads(rp.read_text())
        ids = [lp["loop_id"] for lp in lab["loops"]]
        assert raw["pairs"] == [[ids[i], ids[j]] for i, j in pairs], f"{p.name}: labels changed since the Opus run"
        if not (pre_dir / p.name).exists():
            shutil.copy2(p, pre_dir / p.name)
        mc = load_missed(a.split, c)
        notes = notes_all[c]
        new, log = merge(lab, pairs, raw["answers"], notes, last, sorted(mc) if mc is not None else None)
        new = apply_overrides(new, a.split, c)
        new["source"] = (lab.get("source") or "").replace(" + duplicate-loop merge", "") + " + duplicate-loop merge"
        p.write_text(json.dumps(new, indent=1, ensure_ascii=False))
        n_ok += sum(not r["rejected"] for r in log)
        n_bad += sum(bool(r["rejected"]) for r in log)
        if log:
            lines.append(f"## {p.stem}\n" + "\n".join(
                f"- {'~~' if r['rejected'] else ''}merge {r['drop']} into {r['keep']}{'~~ (rejected: ' + r['rejected'] + ')' if r['rejected'] else ''}: "
                f"{r['item']}. {r['reason']}" for r in log))
    (DATA_PIPELINE / a.split / "merge_dup_log.md").write_text(
        f"# Duplicate-loop merge\n\n{a.split}: {n_ok} merged, {n_bad} rejected by the automatic checks.\n\n" + "\n\n".join(lines) + "\n")
    print(f"{a.split}: {n_ok} merged, {n_bad} rejected" + (f"; not judged yet: {missing}" if missing else ""))


if __name__ == "__main__":
    main()
