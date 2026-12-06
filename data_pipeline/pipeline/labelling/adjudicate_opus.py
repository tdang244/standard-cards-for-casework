#!/usr/bin/env python3
"""Third pass: settle the disagreements between Sonnet's draft and Opus's review, so people only see what stays open.

    python adjudicate_opus.py --split test --cases 54 63w3       # pilot
    python adjudicate_opus.py --split test --workers 3           # all cases (resumable)
    python adjudicate_opus.py --split test --build               # no calls: write <split>/resolved/<case>.json

A disagreement is one (note, cue) where the two label sets differ, or one loop that only one of them has or whose
events differ. A new Opus call sees the case notes, the codebook and each disagreement as two versions X and Y in a
random order, without being told which model wrote which. It picks X, Y or neither and says whether the codebook
settles it (`sure`).
  - sure and X or Y: that version is used (agreed labels are kept as they are);
  - otherwise the disagreement stays open: the sheet is pre-filled with Opus's review and the row gets check = yes,
    with the other version in why_check.
resolved/<case>.json has the same fields as reviewed/<case>.json; build_gold.py uses it for the dev and test key.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from common import CUES, PIPELINE, DATA_PIPELINE, load_notes, notes_block, read_jsonl
from draft_labels import call_claude
from review_opus import MODEL, events_key, loop_match, span_match

EFFORT = "high"
SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["decisions"],
    "properties": {"decisions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["id", "choice", "sure", "reason"],
        "properties": {"id": {"type": "string"}, "choice": {"type": "string", "enum": ["X", "Y", "neither"]},
                       "sure": {"type": "boolean"}, "reason": {"type": "string"}}}}}})


def sonnet_label(merged: dict) -> dict:
    ok = ("single", "repaired")
    return {"spans": [it["version"] for it in merged["items"] if it["kind"] == "span" and it["tier"] in ok],
            "loops": [it["version"] for it in merged["items"] if it["kind"] == "loop" and it["tier"] in ok]}


def disagreements(sonnet: dict, opus: dict) -> tuple[list[dict], dict]:
    """Units where the two label sets differ, and the labels both agree on."""
    units, agreed = [], {"spans": [], "loops": []}
    keys = sorted({(s["note_idx"], s["cue"]) for s in sonnet["spans"] + opus["spans"]})
    for n, c in keys:
        a = [s for s in sonnet["spans"] if (s["note_idx"], s["cue"]) == (n, c)]
        b = [s for s in opus["spans"] if (s["note_idx"], s["cue"]) == (n, c)]
        same = len(a) == len(b) and all(any(span_match(x, y) and x["strength"] == y["strength"] for y in a) for x in b)
        if same:
            agreed["spans"] += b
        else:
            units.append({"kind": "span", "note_idx": n, "cue": c, "sonnet": a, "opus": b})
    used = set()
    for lp in opus["loops"]:
        m = next((i for i, t in enumerate(sonnet["loops"]) if i not in used and loop_match(lp, t)), None)
        if m is not None:
            used.add(m)
            if events_key(sonnet["loops"][m]) == events_key(lp):
                agreed["loops"].append(lp)
                continue
            units.append({"kind": "loop", "note_idx": lp["opened_note"], "sonnet": [sonnet["loops"][m]], "opus": [lp]})
        else:
            units.append({"kind": "loop", "note_idx": lp["opened_note"], "sonnet": [], "opus": [lp]})
    for i, t in enumerate(sonnet["loops"]):
        if i not in used:
            units.append({"kind": "loop", "note_idx": t["opened_note"], "sonnet": [t], "opus": []})
    return units, agreed


def show(kind: str, versions: list[dict]) -> object:
    if not versions:
        return "no label" if kind == "span" else "no loop"
    if kind == "span":
        return [{"quote": s["quote"], "strength": s["strength"]} for s in versions]
    lp = versions[0]
    return {k: lp[k] for k in ("item", "type", "opened_note", "opened_quote", "recorded", "unknown", "events")}


def units_for_prompt(case_id: str, units: list[dict]) -> tuple[list[dict], dict]:
    """Each unit with X/Y in a fixed random order; returns the prompt items and {id: which model is X}."""
    items, x_is = [], {}
    for k, u in enumerate(units):
        uid = f"d{k + 1}"
        first = "sonnet" if random.Random(f"xy-{case_id}-{uid}").random() < 0.5 else "opus"
        second = "opus" if first == "sonnet" else "sonnet"
        x_is[uid] = first
        what = (f"Note {u['note_idx']}, cue {u['cue']} ({CUES[u['cue']][0]})" if u["kind"] == "span"
                else f"a loop opened in Note {u['note_idx']}")
        items.append({"id": uid, "about": what, "X": show(u["kind"], u[first]), "Y": show(u["kind"], u[second])})
    return items, x_is


def describe(kind: str, versions: list[dict]) -> str:
    if not versions:
        return "no label" if kind == "span" else "no loop"
    if kind == "span":
        return "; ".join(f"{s['strength']} \"{s['quote'][:70]}\"" for s in versions)
    lp = versions[0]
    return f"{lp['item']} (events: " + (", ".join(f"Note {e['note_idx']} {e['stage']}/{e['link']}" for e in lp["events"]) or "none") + ")"


def resolve(case: dict, rev: dict, merged: dict, raw: dict | None) -> dict:
    units, agreed = disagreements(sonnet_label(merged), rev["label"])
    items, x_is = units_for_prompt(case["case_id"], units)
    dec = {d["id"]: d for d in (raw or {}).get("labels", {}).get("decisions", [])}
    spans, loops = list(agreed["spans"]), list(agreed["loops"])
    note_flags, open_loops, stats = defaultdict(list), [], Counter()
    for it, u in zip(items, units):
        d = dec.get(it["id"])
        pick = None
        if d and d["sure"] and d["choice"] in ("X", "Y"):
            pick = x_is[it["id"]] if d["choice"] == "X" else ("opus" if x_is[it["id"]] == "sonnet" else "sonnet")
        chosen = u[pick] if pick else u["opus"]
        stats[f"{u['kind']}_{'settled_' + pick if pick else 'open'}"] += 1
        (spans if u["kind"] == "span" else loops).extend(chosen)
        if not pick:
            other = describe(u["kind"], u["sonnet"])
            why = (d["reason"] if d else "no decision returned")
            if u["kind"] == "span":
                note_flags[u["note_idx"]].append(f"cue {u['cue']} unsettled: pre-filled {describe('span', u['opus'])}; "
                                                 f"other labeller: {other}. Tie-breaker: {why}")
            elif u["opus"]:
                open_loops.append((u["opus"][0], f"loop unsettled; other labeller: {other}. Tie-breaker: {why}"))
            else:  # only Sonnet had this loop: put it on the sheet so a person can keep or delete it
                loops.append(u["sonnet"][0])
                open_loops.append((u["sonnet"][0], f"only one labeller opened this loop; delete it if the rules do not "
                                                   f"support it. Tie-breaker: {why}"))
    loops.sort(key=lambda l: l["opened_note"])
    loop_flags = {}
    for k, lp in enumerate(loops):
        lp = loops[k] = dict(lp, loop_id=f"L{k + 1}")
        for o, why in open_loops:
            if o["opened_note"] == lp["opened_note"] and o["opened_quote"] == lp["opened_quote"] and o["item"] == lp["item"]:
                loop_flags[lp["loop_id"]] = [why]
    for n, fl in rev["note_flags"].items():  # Opus labels that failed a check stay visible
        note_flags[int(n)] += [x for x in fl if "failed a check" in x]
    label = {"unit_id": case["case_id"], "client": case["client"],
             "spans": sorted(spans, key=lambda s: (s["note_idx"], s["cue"])), "loops": loops}
    return {"case_id": case["case_id"], "client": case["client"], "label": label,
            "note_flags": {str(k): v for k, v in sorted(note_flags.items()) if v}, "loop_flags": loop_flags,
            "decisions": [{**it, **dec.get(it["id"], {}), "x_is": x_is[it["id"]]} for it in items], "stats": dict(stats)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--cases", nargs="+", default=None)
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    notes_all = load_notes()
    cases = [c for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl") if not a.cases or c["case_id"] in a.cases]
    raw_dir, out_dir = DATA_PIPELINE / a.split / "drafts" / "adjudicate", DATA_PIPELINE / a.split / "resolved"
    raw_dir.mkdir(parents=True, exist_ok=True)
    load = lambda d, cid: json.loads((DATA_PIPELINE / a.split / d / f"{cid}.json").read_text())

    if a.build:
        out_dir.mkdir(parents=True, exist_ok=True)
        tot, missing = Counter(), []
        for c in cases:
            p = raw_dir / f"{c['case_id']}.json"
            if not p.exists():
                missing.append(c["case_id"])
                continue
            r = resolve(c, load("reviewed", c["case_id"]), load("merged", c["case_id"]), json.loads(p.read_text()))
            (out_dir / f"{c['case_id']}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
            tot.update(r["stats"])
            tot["notes_flagged"] += len(r["note_flags"])
            tot["loops_flagged"] += len(r["loop_flags"])
            tot["notes"] += len(c["notes"])
        print(f"{a.split}: resolved {len(cases) - len(missing)} cases; " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())))
        if missing:
            print("no tie-breaker yet for:", missing)
        return

    tpl = (PIPELINE / "prompts" / "adjudicate_prompt.md").read_text(encoding="utf-8").replace(
        "{codebook}", (DATA_PIPELINE / "codebook_standard6.md").read_text(encoding="utf-8"))
    todo = [c for c in cases if not (raw_dir / f"{c['case_id']}.json").exists()]
    print(f"{a.split} ({MODEL}, effort {EFFORT}): {len(todo)} cases", flush=True)

    def work(c: dict) -> str:
        units, _ = disagreements(sonnet_label(load("merged", c["case_id"])), load("reviewed", c["case_id"])["label"])
        items, _ = units_for_prompt(c["case_id"], units)
        if not items:
            (raw_dir / f"{c['case_id']}.json").write_text(json.dumps({"case_id": c["case_id"], "labels": {"decisions": []}}))
            return f"{c['case_id']}: no disagreements"
        idxs = [n["note_idx"] for n in c["notes"]]
        prompt = (tpl.replace("{client}", str(c["client"])).replace("{case_id}", c["case_id"]).replace("{last}", str(idxs[-1]))
                  .replace("{notes}", notes_block(notes_all[c["client"]], idxs))
                  .replace("{units}", json.dumps(items, indent=1, ensure_ascii=False)))
        r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            return f"{c['case_id']}: ERROR {r['error'][:200]}"
        (raw_dir / f"{c['case_id']}.json").write_text(json.dumps({"case_id": c["case_id"], "model": MODEL, "effort": EFFORT, **r},
                                                                 indent=1, ensure_ascii=False))
        ds = r["labels"]["decisions"]
        return (f"{c['case_id']}: {len(items)} disagreements, {sum(d['sure'] for d in ds)} sure, "
                f"{r['seconds']}s, ${r.get('cost_usd') or 0:.2f}")

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(work, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.exit(main())
