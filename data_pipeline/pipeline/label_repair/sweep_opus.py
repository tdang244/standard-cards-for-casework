#!/usr/bin/env python3
"""Targeted pass over the labels for the kinds of error the teammate found in clients 83 and 102.

    python sweep_opus.py --split train --clients 83 102        # pilot (then: python sweep_check.py)
    python sweep_opus.py --split train                         # every batch-1 client (resumable)
    python sweep_opus.py --split train --apply                 # no calls: apply the changes to train/labels/
    python sweep_opus.py --split dev [--apply]                 # same for dev/gold/

The error kinds are in sweep_patterns.md (P2 to P9; P1, missed contacts, is handled by missed_contact.py). Opus
5.5 sees the codebook, the patterns, one chunk of notes (training: the same 15-note chunks as the drafts, with
CONTEXT and LATER notes) and the current labels of that chunk with ids, and returns only changes, each tagged
with a pattern and a reason. --apply applies them one by one; a new or changed label that fails an automatic
check (auto_checks.check_label, using the missed-contact notes) is rejected and logged, not applied.
The labels before the first --apply are kept in <labels dir>_pre_sweep/; --apply always starts from that copy,
so it can be re-run. Log: <split>/sweep_log.md.

--round 3 only adds missing loops and events (sweep_patterns_r3.md, P16 to P19), from the second audit.
--round 2 is a second pass with more patterns (P10 to P15, from a random audit of other clients). It starts from
the labels after round 1, keeps them in <labels dir>_pre_sweep2/, and writes <split>/sweep2/ and sweep2_log.md.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import random
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from auto_checks import check_label
from common import PIPELINE, DATA_PIPELINE, load_notes, notes_block
from draft_labels import call_claude, read_clients_file, units
from missed_contact import load as load_missed

MODEL, EFFORT = "claude-opus-5-5", "high"
_schema = json.loads((PIPELINE / "schema.json").read_text())["properties"]
SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["changes"],
    "properties": {"changes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["op", "pattern", "reason"],
        "properties": {
            "op": {"type": "string", "enum": ["remove", "set_cue", "add_span", "add_loop", "replace_loop"]},
            "pattern": {"type": "string", "enum": [f"P{k}" for k in range(2, 20)]},
            "target": {"type": "string"}, "cue": {"type": "integer", "minimum": 1, "maximum": 6},
            "span": _schema["spans"]["items"], "loop": _schema["loops"]["items"],
            "reason": {"type": "string"}}}}}})


ROUND = 1


def tag(name: str) -> str:
    """'sweep' -> 'sweep' in round 1, 'sweep2' in round 2."""
    return name if ROUND == 1 else f"{name}{ROUND}"


def label_dir(split: str) -> Path:
    # test: plain copies of the resolved labels (seed_test_labels.py); sync_test_resolved.py writes them back
    return DATA_PIPELINE / split / ("gold" if split == "dev" else "labels")


def label_path(split: str, unit: dict) -> Path:
    return label_dir(split) / f"{unit['client'] if split == 'train' else unit['unit_id']}.json"


def base_label(split: str, unit: dict) -> dict:
    """The label as it was before the sweep."""
    p = label_path(split, unit)
    pre = p.parent.parent / (p.parent.name + tag("_pre_sweep")) / p.name
    return json.loads((pre if pre.exists() else p).read_text())


def chunk_ids(label: dict, unit: dict) -> tuple[dict, dict]:
    """{id: index} for the spans in the TARGET notes and the loops opened there."""
    target = set(unit["target"])
    spans = {f"S{k + 1}": i for k, i in enumerate(i for i, s in enumerate(label["spans"]) if s["note_idx"] in target)}
    loops = {f"L{k + 1}": i for k, i in enumerate(i for i, lp in enumerate(label["loops"]) if lp["opened_note"] in target)}
    return spans, loops


def labels_for_prompt(label: dict, unit: dict) -> str:
    spans, loops = chunk_ids(label, unit)
    show = {"spans": [{"id": k, **label["spans"][i]} for k, i in spans.items()],
            "loops": [{"id": k, **{f: v for f, v in label["loops"][i].items() if f != "loop_id"}} for k, i in loops.items()]}
    return json.dumps(show, indent=1, ensure_ascii=False)


def prompt_for(tpl: str, unit: dict, label: dict, notes: dict[int, str]) -> str:
    parts = []
    if unit["context"]:
        parts.append("CONTEXT notes (earlier notes, for recognising follow-ups; do not label):\n" + notes_block(notes, unit["context"]))
    parts.append("TARGET notes (check these labels):\n" + notes_block(notes, unit["target"]))
    if unit["later"]:
        parts.append("LATER notes (only for events of loops opened in TARGET notes):\n" + notes_block(notes, unit["later"]))
    return (tpl.replace("{last_note_rule}", f"for this {'client' if unit['context'] or unit['later'] else 'case'} that is Note {unit['record_last']}")
            .replace("{notes_header}", f"NOTES (client {unit['client']}, part {unit['unit_id']})")
            .replace("{notes}", "\n\n".join(parts)).replace("{labels}", labels_for_prompt(label, unit)))


def item_ok(kind: str, item: dict, notes: dict[int, str], last: int, missed: list[int] | None) -> list[str]:
    lab = {"spans": [item], "loops": []} if kind == "span" else {"spans": [], "loops": [item]}
    return [x["code"] for x in check_label(lab, notes, last, missed) if x["fail"]]


def apply_changes(label: dict, raws: list[dict], notes: dict[int, str], last: int, missed: list[int] | None):
    """Apply each chunk's changes to the label; returns (label, log rows)."""
    spans, loops = [dict(s) for s in label["spans"]], [dict(lp) for lp in label["loops"]]
    gone_s, gone_l, log = set(), set(), []
    for raw in raws:
        unit = raw["unit"]
        sid, lid = chunk_ids({"spans": label["spans"], "loops": label["loops"]}, unit)
        target, seen = set(unit["target"]), set(unit["target"]) | set(unit["later"])
        for ch in raw["labels"]["changes"]:
            op, t, why = ch["op"], ch.get("target", ""), None
            row = {"unit": unit["unit_id"], "op": op, "pattern": ch["pattern"], "target": t, "reason": ch["reason"]}
            if ROUND == 3 and (op in ("set_cue", "add_span") or (op == "remove" and t.startswith("S"))):
                row.update(applied=False, rejected="round 3 changes loops only")
                log.append(row)
                continue
            if op == "remove":
                if t in sid:
                    gone_s.add(sid[t]); row["before"] = spans[sid[t]]
                elif t in lid:
                    gone_l.add(lid[t]); row["before"] = loops[lid[t]]
                else:
                    why = "unknown target"
            elif op == "set_cue":
                if t not in sid or not ch.get("cue"):
                    why = "unknown target or no cue"
                else:
                    new = dict(spans[sid[t]], cue=ch["cue"])
                    why = ", ".join(item_ok("span", new, notes, last, missed)) or None
                    if not why:
                        row["before"] = spans[sid[t]]; spans[sid[t]] = new; row["after"] = new
            elif op == "add_span":
                s = ch.get("span")
                if not s or s["note_idx"] not in target:
                    why = "span missing or outside TARGET notes"
                elif any(x["note_idx"] == s["note_idx"] and x["cue"] == s["cue"] and x["quote"] == s["quote"] for x in spans):
                    why = "already labelled"
                else:
                    why = ", ".join(item_ok("span", s, notes, last, missed)) or None
                    if not why:
                        spans.append(dict(s)); row["after"] = s
            elif op in ("add_loop", "replace_loop"):
                lp = ch.get("loop")
                if not lp or lp["opened_note"] not in target:
                    why = "loop missing or not opened in TARGET notes"
                elif op == "replace_loop" and t not in lid:
                    why = "unknown target"
                elif any(e["note_idx"] not in seen for e in lp["events"]):
                    why = "event outside the notes shown"
                else:
                    why = ", ".join(item_ok("loop", lp, notes, last, missed)) or None
                    if not why:
                        if op == "replace_loop":
                            row["before"] = loops[lid[t]]
                            loops[lid[t]] = dict(lp, loop_id=loops[lid[t]].get("loop_id"))
                        else:
                            loops.append(dict(lp))
                        row["after"] = lp
            row["applied"] = why is None
            if why:
                row["rejected"] = why
            log.append(row)
    spans = [s for i, s in enumerate(spans) if i not in gone_s]
    loops = sorted((lp for i, lp in enumerate(loops) if i not in gone_l), key=lambda lp: lp["opened_note"])
    for k, lp in enumerate(loops):
        lp["loop_id"] = f"L{k + 1}"
    return dict(label, spans=sorted(spans, key=lambda s: (s["note_idx"], s["cue"])), loops=loops), log


def apply_overrides(label: dict, split: str, client: int) -> dict:
    """Decisions a person made (train/human_overrides.json) win over any sweep round."""
    path = DATA_PIPELINE / "train" / "human_overrides.json"
    if split != "train" or not path.exists():
        return label
    for o in json.loads(path.read_text()):
        if o["client"] != client:
            continue
        if o["op"] == "remove_event":
            for lp in label["loops"]:
                if lp["opened_note"] == o["opened_note"]:
                    lp["events"] = [e for e in lp["events"] if e["note_idx"] != o["event_note"]]
    return label


def write_sample(rows: list[dict], notes_all, k: int = 15) -> None:
    """A random sample of applied changes outside clients 83 and 102 (her examples are in the prompt), for a person."""
    import csv
    pool = [r for r in rows if r["applied"] and r["client"] not in (83, 102)]
    pick = random.Random("sweep-sample").sample(pool, min(k, len(pool)))
    out = DATA_PIPELINE / "train" / "teammate_comments" / f"{tag('sweep')}_sample.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["client", "note", "pattern", "op", "reason", "before", "after", "note_text", "agree (yes/no)", "comment"])
        for r in pick:
            it = r.get("after") or r.get("before") or {}
            n = it.get("note_idx", it.get("opened_note"))
            w.writerow([r["client"], n, r["pattern"], r["op"], r["reason"],
                        json.dumps(r.get("before"), ensure_ascii=False) if r.get("before") else "",
                        json.dumps(r.get("after"), ensure_ascii=False) if r.get("after") else "",
                        notes_all[r["client"]].get(n, ""), "", ""])
    print(f"wrote {out.relative_to(DATA_PIPELINE)}: {len(pick)} changes for a person to check")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--clients", nargs="+", type=int, default=None)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--round", type=int, default=1, choices=[1, 2, 3])
    a = ap.parse_args()
    global ROUND
    ROUND = a.round
    notes_all = load_notes()
    clients = a.clients or (read_clients_file(DATA_PIPELINE / "train" / "batch1_clients.txt") if a.split == "train" else None)
    us = [u for u in units(a.split, clients) if label_path(a.split, u).exists()]
    raw_dir = DATA_PIPELINE / a.split / tag("sweep")
    raw_dir.mkdir(parents=True, exist_ok=True)

    if a.apply:
        groups: dict[Path, list[dict]] = {}
        for u in us:
            groups.setdefault(label_path(a.split, u), []).append(u)
        pre_dir = label_dir(a.split).parent / (label_dir(a.split).name + tag("_pre_sweep"))
        tot, lines, missing, all_rows = Counter(), [], [], []
        for path, gu in groups.items():
            raws = []
            for u in gu:
                rp = raw_dir / f"{u['unit_id']}.json"
                if rp.exists():
                    raws.append({**json.loads(rp.read_text()), "unit": u})
                else:
                    missing.append(u["unit_id"])
            if not raws:
                continue
            pre_dir.mkdir(exist_ok=True)
            if not (pre_dir / path.name).exists():
                shutil.copy2(path, pre_dir / path.name)
            label = json.loads((pre_dir / path.name).read_text())
            c = gu[0]["client"]
            mc = load_missed(a.split, c)
            notes = {i: notes_all[c][i] for i in sorted({n for u in gu for n in u["target"] + u["context"] + u["later"]})}
            new, log = apply_changes(label, raws, notes, gu[0]["record_last"], sorted(mc) if mc is not None else None)
            new = apply_overrides(new, a.split, c)
            mark = " + pattern sweep" + ("" if ROUND == 1 else f" r{ROUND}")
            new["source"] = (label.get("source") or "").replace(mark, "") + mark
            path.write_text(json.dumps(new, indent=1, ensure_ascii=False))
            all_rows += [dict(r, client=c) for r in log]
            for r in log:
                tot[(r["pattern"], r["op"], "applied" if r["applied"] else "rejected")] += 1
            lines.append(f"## {path.stem}\n" + "\n".join(
                f"- {'' if r['applied'] else '~~'}{r['pattern']} {r['op']} {r['target']}{'' if r['applied'] else '~~ (rejected: ' + r['rejected'] + ')'}"
                f" [{r['unit']}]: {r['reason']}" + (f"\n  - after: {json.dumps(r['after'], ensure_ascii=False)[:300]}" if r.get("after") else "")
                + (f"\n  - before: {json.dumps(r['before'], ensure_ascii=False)[:300]}" if r.get("before") else "")
                for r in log))
        summary = Counter()
        for (p, op, st), v in tot.items():
            summary[(p, st)] += v
        head = ["# Pattern sweep log", "", f"{a.split}: {len(groups)} label files. Struck-through changes were rejected by the automatic checks.", "",
                "| pattern | applied | rejected |", "|---|---|---|"]
        head += [f"| {p} | {summary[(p, 'applied')]} | {summary[(p, 'rejected')]} |" for p in sorted({p for p, _ in summary})]
        (DATA_PIPELINE / a.split / f"{tag('sweep')}_log.md").write_text("\n".join(head) + "\n\n" + "\n\n".join(lines) + "\n")
        print(f"{a.split}: applied {sum(v for (_, _, s), v in tot.items() if s == 'applied')}, "
              f"rejected {sum(v for (_, _, s), v in tot.items() if s == 'rejected')}; by pattern: "
              + ", ".join(f"{p} {summary[(p, 'applied')]}" for p in sorted({p for p, _ in summary})))
        if missing:
            print("not swept yet:", missing)
        if a.split == "train":
            write_sample(all_rows, notes_all)
        return

    tpl = (PIPELINE / "prompts" / ("sweep_patterns_r3.md" if ROUND == 3 else "sweep_patterns.md")).read_text(encoding="utf-8")
    if ROUND == 1:  # round 1 ran without the round-2 patterns
        tpl = tpl.split("<!-- round 2 -->")[0] + tpl.split("<!-- end round 2 -->")[1]
    tpl = tpl.replace(
        "{codebook}", (DATA_PIPELINE / "codebook_standard6.md").read_text(encoding="utf-8"))
    todo = [u for u in us if not (raw_dir / f"{u['unit_id']}.json").exists()]
    random.Random(0).shuffle(todo)  # spread the big clients over the workers
    print(f"{a.split} ({MODEL}, effort {EFFORT}): {len(todo)} chunks", flush=True)

    def work(u: dict) -> str:
        prompt = prompt_for(tpl, u, base_label(a.split, u), notes_all[u["client"]])
        r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            return f"{u['unit_id']}: ERROR {r['error'][:200]}"
        (raw_dir / f"{u['unit_id']}.json").write_text(json.dumps(
            {"unit_id": u["unit_id"], "model": MODEL, "effort": EFFORT, **r}, indent=1, ensure_ascii=False))
        ch = Counter(c["pattern"] for c in r["labels"]["changes"])
        return f"{u['unit_id']}: {sum(ch.values())} changes {dict(ch)}, {r['seconds']}s, ${r.get('cost_usd') or 0:.2f}"

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(work, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
