#!/usr/bin/env python3
"""Fix or settle the review items automatically, so people only see what a script cannot verify.

    python repair_review.py --clients-file ../train/batch1_clients.txt
    python repair_review.py --clients-file ... --no-model      # script-only repairs and rule drops

Runs on data_pipeline/train/merged/<client>.json after merge_drafts.py, on items with tier `review` only:
  - re-check first (a rule may have been widened since the merge: such items become `repaired`, "passes now");
  - a rule the codebook defines (a retry with no earlier missed contact, goods provided as a retry/plan change or
    as a loop, a loop in the last note, the template line) -> tier `dropped`;
  - a quote not copied exactly -> the closest passage of the note (difflib, similarity >= 0.9, under 20 words);
  - a quote of 20+ words, or one difflib cannot place -> Sonnet is asked for the shortest exact phrase from the note
    that still shows the label. An answer is used only if it is an exact substring of the note, under 20 words,
    and the item then passes every check.
Fixed items get tier `repaired` (the draft is kept in `original`). Anything else stays `review`.
Every change is listed in train/repair_log.md. Already repaired or dropped items are skipped.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import difflib
import json
from collections import Counter

from auto_checks import check_label
from common import TRAIN, load_notes, norm, quote_in
from draft_labels import EFFORT, MODEL, call_claude, read_clients_file

RULE_DROPS = {"retry_without_no_contact", "provision_as_cue", "provision_opens_loop", "opened_in_last_note",
              "template_line", "event_not_after_opening", "note_missing", "bad_value"}
QUOTE_CODES = {"quote_not_verbatim", "quote_too_long"}
MAX_WORDS = 19

FIX_SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["fixes"],
    "properties": {"fixes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["id", "quote"],
        "properties": {"id": {"type": "string"}, "quote": {"type": "string"}}}}}})

FIX_PROMPT = """Each item below has a label on a case note and a quote that is either too long (20 words or more) or not
copied exactly from the note. For each item, return the shortest phrase copied character for character from the
note (keep [NAME], [ORG], capitals, typos and punctuation; no "...") that still shows what the label says, under 20
words. Return the phrase only, no added words. If no such phrase exists, return an empty string.

{items}
"""


def fails(kind: str, v: dict, notes: dict[int, str], last: int) -> list[dict]:
    one = {"spans": [v], "loops": []} if kind == "span" else {"spans": [], "loops": [v]}
    return [x for x in check_label(one, notes, last) if x["fail"]]


def closest_passage(quote: str, text: str, min_ratio: float = 0.9) -> str | None:
    """The run of words in `text` most like `quote` (lengths within 3 words); None if nothing is close enough."""
    words, q = norm(text).split(" "), norm(quote).lower()
    n = len(q.split())
    best, best_r = None, 0.0
    for size in range(max(1, n - 3), n + 4):
        for i in range(0, max(1, len(words) - size + 1)):
            cand = " ".join(words[i:i + size])
            r = difflib.SequenceMatcher(None, q, cand.lower()).ratio()
            if r > best_r:
                best, best_r = cand, r
    if best and not q.endswith((".", ",", ";", ":")):
        best = best.rstrip(".,;:")  # still an exact substring, without punctuation the quote did not have
    if best and best_r >= min_ratio and len(best.split()) <= MAX_WORDS:
        return best
    return None


def acceptable(quote: str, text: str) -> bool:
    return bool(quote.strip()) and quote_in(quote, text) and len(quote.split()) <= MAX_WORDS


def quote_slots(kind: str, v: dict, failed: list[dict]) -> list[tuple]:
    """Which quotes in this item failed: ('quote',) for a span, ('opened_quote',) or ('event', j) for a loop."""
    out = []
    for x in failed:
        if x["code"] not in QUOTE_CODES:
            continue
        ref = x["ref"]
        slot = ("quote",) if kind == "span" else (("opened_quote",) if ref[0] == "loop" else ("event", ref[2]))
        if slot not in out:
            out.append(slot)
    return out


def get_slot(v: dict, slot: tuple) -> tuple[str, int]:
    if slot[0] == "quote":
        return v["quote"], v["note_idx"]
    if slot[0] == "opened_quote":
        return v["opened_quote"], v["opened_note"]
    e = v["events"][slot[1]]
    return e["quote"], e["note_idx"]


def set_slot(v: dict, slot: tuple, q: str) -> None:
    if slot[0] == "quote":
        v["quote"] = q
    elif slot[0] == "opened_quote":
        v["opened_quote"] = q
    else:
        v["events"][slot[1]]["quote"] = q


def describe(kind: str, v: dict, slot: tuple) -> str:
    if kind == "span":
        return f"cue {v['cue']} ({v.get('shows', '')})"
    if slot[0] == "opened_quote":
        return f"opens a loop: {v['item']}"
    return f"a later mention of {v['item']} ({v['events'][slot[1]]['stage']})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clients-file", required=True)
    ap.add_argument("--no-model", action="store_true")
    a = ap.parse_args()
    clients = read_clients_file(a.clients_file)
    notes_all = load_notes()
    merged = {c: json.loads((TRAIN / "merged" / f"{c}.json").read_text()) for c in clients
              if (TRAIN / "merged" / f"{c}.json").exists()}
    log, ask, counts = [], [], Counter()
    for c, m in merged.items():
        notes, last = notes_all[c], max(notes_all[c])
        for it in m["items"]:
            if it["tier"] != "review":
                continue
            v = json.loads(json.dumps(it["version"]))
            failed = fails(it["kind"], v, notes, last)
            rid = f"{c}-{it['id']}"
            if not failed:
                it.update(tier="repaired", original=it["version"], version=v, repair="passes the checks now (rule widened)")
                log.append((rid, it["why"], "passes now", ""))
                continue
            rule = sorted({x["code"] for x in failed} & RULE_DROPS)
            if rule:
                it.update(tier="dropped", repair=f"dropped by rule: {', '.join(rule)}")
                log.append((rid, it["why"], "dropped", ", ".join(rule)))
                continue
            pending = []
            for slot in quote_slots(it["kind"], v, failed):
                q, n = get_slot(v, slot)
                fixed = q if acceptable(q, notes[n]) else None
                if fixed is None and not quote_in(q, notes[n]):
                    fixed = closest_passage(q, notes[n])
                if fixed:
                    set_slot(v, slot, fixed)
                else:
                    pending.append(slot)
            if not pending and not fails(it["kind"], v, notes, last):
                it.update(tier="repaired", original=it["version"], version=v, repair="quote matched to the note by script")
                log.append((rid, it["why"], "script fix", ""))
            else:
                ask.append({"rid": rid, "client": c, "it": it, "v": v, "slots": pending})

    if ask and not a.no_model:
        reqs = []
        for k, x in enumerate(ask):
            for s in x["slots"]:
                q, n = get_slot(x["v"], s)
                reqs.append({"id": f"{k}:{s[0]}:{s[1] if len(s) > 1 else ''}", "label": describe(x["it"]["kind"], x["v"], s),
                             "current_quote": q, "note": notes_all[x["client"]][n], "_x": x, "_slot": s, "_n": n})
        answers = {}
        for b in range(0, len(reqs), 40):
            batch = [{k: v for k, v in r.items() if not k.startswith("_")} for r in reqs[b:b + 40]]
            r = call_claude(FIX_PROMPT.replace("{items}", json.dumps(batch, indent=1, ensure_ascii=False)), MODEL, FIX_SCHEMA, EFFORT)
            if "error" in r:
                print("model error:", r["error"][:200])
                continue
            counts["model_cost_usd_x1000"] += round(1000 * (r.get("cost_usd") or 0))
            answers.update({f["id"]: f["quote"] for f in r["labels"]["fixes"]})
        for r in reqs:
            q = norm(answers.get(r["id"], ""))
            if acceptable(q, notes_all[r["_x"]["client"]][r["_n"]]):
                set_slot(r["_x"]["v"], r["_slot"], q)
                r["_x"]["slots"] = [s for s in r["_x"]["slots"] if s != r["_slot"]]
    for x in ask:
        it, notes = x["it"], notes_all[x["client"]]
        if not x["slots"] and not fails(it["kind"], x["v"], notes, max(notes)):
            it.update(tier="repaired", original=it["version"], version=x["v"], repair="quote shortened or matched by Sonnet, verified by script")
            log.append((x["rid"], it["why"], "model fix", ""))
        else:
            log.append((x["rid"], it["why"], "still needs review", ""))

    from merge_drafts import provisional_label  # after the items are settled
    for c, m in merged.items():
        m["label"] = provisional_label(m["unit_id"], c, m["items"])
        (TRAIN / "merged" / f"{c}.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
    tiers = Counter(it["tier"] for m in merged.values() for it in m["items"])
    lines = ["# Automatic repairs of the review queue", "",
             f"Tiers now: " + ", ".join(f"{k} {v}" for k, v in sorted(tiers.items())), "",
             "| Item | Failed check | Outcome | Rule |", "|---|---|---|---|"]
    lines += [f"| {rid} | {why} | {out} | {rule} |" for rid, why, out, rule in log]
    lines += ["", "Before/after quotes for repaired items are in merged/<client>.json (`original` vs `version`)."]
    (TRAIN / "repair_log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(Counter(out for _, _, out, _ in log), "| tiers:", dict(tiers),
          f"| model cost ${counts['model_cost_usd_x1000'] / 1000:.2f}")


if __name__ == "__main__":
    main()
