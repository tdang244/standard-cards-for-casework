#!/usr/bin/env python3
"""Second, independent pass on the dev/test drafts: Opus 5.5 reviews Sonnet's labels and returns the corrected,
complete label set for each case, with a reason for every change.

    python review_opus.py --split dev --limit 2          # pilot: two cases
    python review_opus.py --split test --workers 3       # all cases (resumable: done cases are skipped)
    python review_opus.py --split test --build           # no calls: write <split>/reviewed/<case>.json
    python review_opus.py --split train --clients-file ../train/batch1_clients.txt            # training chunks
    python review_opus.py --split train --clients-file ../train/batch1_clients.txt --build --write-labels

Training is reviewed in the same 15-note chunks it was drafted in (CONTEXT notes before, LATER notes after, only
TARGET notes labelled); --build joins the chunks into one reviewed label per client (train/reviewed/<client>.json)
and --write-labels makes those the training labels (train/labels/), replacing the human spot check.

Calls: one per case, raw output in <split>/drafts/opus/<case>.json (locked by make_manifest.py).
Build: Opus's labels are run through the same automatic checks as the drafts (exact quotes, under 20 words, codebook
rules); a label that fails is left out and flagged. Each label is then compared with Sonnet's passing labels:
  - agreed:  same note, cue, strength and quote (spans), or same opening and the same events (loops);
  - changed: anything else, and every Sonnet label Opus removed.
reviewed/<case>.json holds Opus's label plus note and loop flags where the two models disagree. The flags were meant
for a human check of the disagreements; that check was not run (see the README), so the Opus label is used as is.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from auto_checks import check_label, failing_refs
from common import PIPELINE, TRAIN, DATA_PIPELINE, load_notes, notes_block, read_jsonl
from draft_labels import call_claude, read_clients_file, units
from merge_drafts import overlap

MODEL, EFFORT = "claude-opus-5-5", "high"


def template() -> str:
    codebook = (DATA_PIPELINE / "codebook_standard6.md").read_text(encoding="utf-8")
    example = json.loads((PIPELINE / "prompt_example" / "client10_labels.json").read_text())
    ex = {"spans": example["spans"], "loops": [{k: v for k, v in lp.items() if k != "loop_id"} for lp in example["loops"]]}
    return ((PIPELINE / "prompts" / "review_prompt.md").read_text(encoding="utf-8")
            .replace("{codebook}", codebook)
            .replace("{example_notes}", notes_block(load_notes()[10]))
            .replace("{example_labels}", json.dumps(ex, indent=1, ensure_ascii=False)))


def schema() -> str:
    s = json.loads((PIPELINE / "schema.json").read_text())
    s["required"] = ["spans", "loops", "changes"]
    s["properties"]["changes"] = {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["note_idx", "what", "reason"],
        "properties": {"note_idx": {"type": "integer"}, "what": {"type": "string"}, "reason": {"type": "string"}}}}
    return json.dumps(s)


def draft_for_prompt(merged: dict) -> dict:
    """Sonnet's labels as the reviewer sees them; labels that failed an automatic check say which."""
    out = {"spans": [], "loops": []}
    for it in merged["items"]:
        v = {k: x for k, x in it["version"].items() if k != "loop_id"}
        if it["tier"] == "review":
            v["failed_automatic_check"] = it["why"]
        out["spans" if it["kind"] == "span" else "loops"].append(v)
    return out


def case_prompt(tpl: str, case: dict, merged: dict, notes: dict[int, str]) -> str:
    idxs = [n["note_idx"] for n in case["notes"]]
    return (tpl.replace("{last_note_rule}", f"for this case that is Note {idxs[-1]}")
            .replace("{notes_header}", f"CASE NOTES (client {case['client']}, case {case['case_id']}; all notes are in the case)")
            .replace("{notes}", notes_block(notes, idxs))
            .replace("{draft}", json.dumps(draft_for_prompt(merged), indent=1, ensure_ascii=False)))


def chunk_draft(merged: dict, unit: dict) -> dict:
    """The part of a training client's merged items that belongs to one chunk: spans in TARGET notes, loops opened there."""
    target = set(unit["target"])
    keep = [it for it in merged["items"] if it["tier"] != "dropped" and it["note_idx"] in target]
    return {"items": keep}


def chunk_prompt(tpl: str, unit: dict, merged: dict, notes: dict[int, str]) -> str:
    parts = []
    if unit["context"]:
        parts.append("CONTEXT notes (earlier notes, shown so you can recognize follow-ups; do not label):\n" + notes_block(notes, unit["context"]))
    parts.append("TARGET notes (review and label these):\n" + notes_block(notes, unit["target"]))
    if unit["later"]:
        parts.append("LATER notes (only for events of loops opened in TARGET notes; no spans, no loops opened here):\n"
                     + notes_block(notes, unit["later"]))
    header = (f"NOTES (client {unit['client']}, part {unit['unit_id']}). Return spans only for TARGET notes and loops "
              f"only opened in TARGET notes; their events may be in TARGET or LATER notes")
    return (tpl.replace("{last_note_rule}", f"for this client that is Note {unit['record_last']}")
            .replace("{notes_header}", header).replace("{notes}", "\n\n".join(parts))
            .replace("{draft}", json.dumps(draft_for_prompt(chunk_draft(merged, unit)), indent=1, ensure_ascii=False)))


def join_chunks(raws: list[dict]) -> dict:
    """One training client's label from its reviewed chunks (spans in TARGET notes, loops opened in TARGET notes,
    events after the opening within the notes that chunk showed)."""
    spans, loops, changes = [], [], []
    for r in sorted(raws, key=lambda r: r["target"][0]):
        target, seen = set(r["target"]), set(r["target"]) | set(r["later"])
        lab = r["labels"]
        spans += [s for s in lab["spans"] if s["note_idx"] in target]
        for lp in lab["loops"]:
            if lp["opened_note"] in target:
                lp = dict(lp, events=[e for e in lp["events"] if e["note_idx"] in seen and e["note_idx"] > lp["opened_note"]])
                loops.append(lp)
        changes += [c for c in lab.get("changes", []) if c["note_idx"] in target]
    return {"labels": {"spans": spans, "loops": loops, "changes": changes},
            "resolved_models": sorted({m for r in raws for m in r.get("resolved_models", [])})}


def span_match(a: dict, b: dict) -> bool:
    return a["note_idx"] == b["note_idx"] and a["cue"] == b["cue"] and overlap(a["quote"], b["quote"])


def loop_match(a: dict, b: dict) -> bool:
    return a["opened_note"] == b["opened_note"] and (overlap(a["item"], b["item"]) or overlap(a["opened_quote"], b["opened_quote"]))


def events_key(lp: dict) -> set:
    return {(e["note_idx"], e["stage"], e["link"]) for e in lp["events"]}


def build_case(case: dict, merged: dict, opus: dict, notes: dict[int, str]) -> dict:
    """The reviewed label (Opus's labels that pass the checks) and the rows a person must check, with reasons."""
    last = max(notes)
    lab = opus["labels"]
    bad = failing_refs(check_label(lab, notes, last))
    why_fail = defaultdict(list)
    for x in check_label(lab, notes, last):
        if x["fail"]:
            ref = x["ref"] if x["ref"][0] != "event" else ("loop", x["ref"][1])
            why_fail[ref].append(x["code"])
    passing = ("single", "repaired")
    sonnet = {"spans": [it["version"] for it in merged["items"] if it["kind"] == "span" and it["tier"] in passing],
              "loops": [it["version"] for it in merged["items"] if it["kind"] == "loop" and it["tier"] in passing]}
    reasons = defaultdict(list)
    for ch in lab.get("changes", []):
        reasons[ch["note_idx"]].append(f"Opus: {ch['what']} ({ch['reason']})")
    note_flags, loop_flags, stats = defaultdict(list), {}, Counter()
    spans, loops = [], []
    for i, s in enumerate(lab["spans"]):
        if ("span", i) in bad:
            note_flags[s["note_idx"]].append(f"Opus suggested cue {s['cue']} \"{s['quote'][:60]}\" but it failed a check "
                                             f"({', '.join(sorted(set(why_fail[('span', i)])))}); left out")
            stats["opus_failed_check"] += 1
            continue
        spans.append(s)
        same = [t for t in sonnet["spans"] if span_match(s, t)]
        if same and any(t["strength"] == s["strength"] for t in same):
            stats["spans_agreed"] += 1
        else:
            stats["spans_changed"] += 1
            note_flags[s["note_idx"]].append(f"cue {s['cue']}: " + ("strength changed" if same else "added or changed by Opus"))
    for t in sonnet["spans"]:
        if not any(span_match(s, t) for s in spans):
            stats["spans_removed"] += 1
            note_flags[t["note_idx"]].append(f"Opus removed cue {t['cue']} \"{t['quote'][:60]}\"")
    for i, lp in enumerate(lab["loops"]):
        if ("loop", i) in bad:
            note_flags[lp["opened_note"]].append(f"Opus suggested a loop ({lp['item']}) but it failed a check "
                                                 f"({', '.join(sorted(set(why_fail[('loop', i)])))}); left out")
            stats["opus_failed_check"] += 1
            continue
        loops.append(lp)
    loops.sort(key=lambda l: l["opened_note"])
    for k, lp in enumerate(loops):
        lp["loop_id"] = f"L{k + 1}"
        same = [t for t in sonnet["loops"] if loop_match(lp, t)]
        if same and any(events_key(t) == events_key(lp) for t in same):
            stats["loops_agreed"] += 1
        else:
            stats["loops_changed"] += 1
            r = [x for x in reasons.get(lp["opened_note"], [])] + [x for e in lp["events"] for x in reasons.get(e["note_idx"], [])
                                                                     if lp["item"].lower() in x.lower()]
            loop_flags[lp["loop_id"]] = (["events changed by Opus"] if same else ["loop added or changed by Opus"]) + r[:3]
    for t in sonnet["loops"]:
        if not any(loop_match(lp, t) for lp in loops):
            stats["loops_removed"] += 1
            note_flags[t["opened_note"]].append(f"Opus removed the loop opened here: {t['item']}")
    for n in list(note_flags):
        note_flags[n] += [r for r in reasons.get(n, []) if r not in note_flags[n]][:3]
    label = {"unit_id": case["case_id"], "client": case["client"],
             "spans": sorted(spans, key=lambda s: (s["note_idx"], s["cue"])), "loops": loops}
    return {"case_id": case["case_id"], "client": case["client"], "model": opus.get("resolved_models"),
            "label": label, "note_flags": {str(k): v for k, v in sorted(note_flags.items())}, "loop_flags": loop_flags,
            "changes": lab.get("changes", []), "stats": dict(stats)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT, choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--cases", nargs="+", default=None, help="dev/test case ids, or training unit ids")
    ap.add_argument("--clients-file", default=None, help="training clients")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--write-labels", action="store_true", help="train: make the reviewed labels the training labels")
    a = ap.parse_args()
    notes_all = load_notes()
    raw_dir, rev_dir = DATA_PIPELINE / a.split / "drafts" / "opus", DATA_PIPELINE / a.split / "reviewed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    if a.split == "train":
        clients = read_clients_file(a.clients_file) if a.clients_file else None
        merged = {c: json.loads((TRAIN / "merged" / f"{c}.json").read_text()) for c in (clients or [])}
        jobs = [u for u in units("train", clients) if u["client"] in merged and (not a.cases or u["unit_id"] in a.cases)]
        jobs = [dict(u, case_id=u["unit_id"]) for u in jobs]
    else:
        jobs = [c for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl") if not a.cases or c["case_id"] in a.cases]
        merged = {c["case_id"]: json.loads((DATA_PIPELINE / a.split / "merged" / f"{c['case_id']}.json").read_text()) for c in jobs}

    if a.build:
        rev_dir.mkdir(parents=True, exist_ok=True)
        tot, missing, built = Counter(), [], []
        if a.split == "train":
            groups = defaultdict(list)
            for u in jobs:
                groups[u["client"]].append(u)
            todo = []
            for c, us in sorted(groups.items()):
                raws = [json.loads((raw_dir / f"{u['unit_id']}.json").read_text()) for u in us if (raw_dir / f"{u['unit_id']}.json").exists()]
                if len(raws) < len(us):
                    missing.append(c)
                    continue
                case = {"case_id": str(c), "client": c, "notes": [{"note_idx": i, "text": t} for i, t in sorted(notes_all[c].items())]}
                todo.append((case, merged[c], join_chunks(raws), notes_all[c]))
        else:
            todo = []
            for c in jobs:
                p = raw_dir / f"{c['case_id']}.json"
                if not p.exists():
                    missing.append(c["case_id"])
                    continue
                todo.append((c, merged[c["case_id"]], json.loads(p.read_text()),
                             {n["note_idx"]: notes_all[c["client"]][n["note_idx"]] for n in c["notes"]}))
        for case, m, opus, notes in todo:
            r = build_case(case, m, opus, notes)
            (rev_dir / f"{case['case_id']}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
            built.append(r)
            tot.update(r["stats"])
            tot["notes_flagged"] += len(r["note_flags"])
            tot["notes"] += len(case["notes"])
        print(f"{a.split}: built {len(built)} reviewed {'clients' if a.split == 'train' else 'cases'}; "
              + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())))
        if missing:
            print("no (complete) Opus review yet for:", missing)
        if a.write_labels and a.split == "train":
            (TRAIN / "labels").mkdir(exist_ok=True)
            for r in built:
                (TRAIN / "labels" / f"{r['case_id']}.json").write_text(json.dumps(
                    {"unit_id": r["case_id"], "client": r["client"], "split": "train", "audited": False,
                     "source": "sonnet draft + opus review", "spans": r["label"]["spans"], "loops": r["label"]["loops"]},
                    indent=1, ensure_ascii=False))
            print(f"wrote {len(built)} training label files to train/labels/ (then: python build_train.py)")
        return

    tpl, sch = template(), schema()
    todo = [c for c in jobs if not (raw_dir / f"{c['case_id']}.json").exists()][: a.limit]
    print(f"{a.split} ({a.model}, effort {a.effort}): {len(todo)} {'chunks' if a.split == 'train' else 'cases'} to review", flush=True)

    def work(c: dict) -> str:
        notes = notes_all[c["client"]]
        if a.split == "train":
            prompt = chunk_prompt(tpl, c, merged[c["client"]], notes)
        else:
            prompt = case_prompt(tpl, c, merged[c["case_id"]], notes)
        r = call_claude(prompt, a.model, sch, a.effort)
        if "error" in r:
            r = call_claude(prompt, a.model, sch, a.effort)
        if "error" in r:
            return f"{c['case_id']}: ERROR after {r.get('seconds')}s: {r['error'][:200]}"
        extra = {k: c[k] for k in ("target", "context", "later", "record_last") if k in c}
        (raw_dir / f"{c['case_id']}.json").write_text(json.dumps({"case_id": c["case_id"], "client": c["client"], **extra,
                                                                  "model": a.model, "effort": a.effort, **r}, indent=1, ensure_ascii=False))
        lab = r["labels"]
        return (f"{c['case_id']}: {len(lab['spans'])} spans, {len(lab['loops'])} loops, {len(lab['changes'])} changes, "
                f"{r['seconds']}s, ${r.get('cost_usd') or 0:.2f}, {r.get('resolved_models')}")

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(work, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.exit(main())
