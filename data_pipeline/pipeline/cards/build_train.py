#!/usr/bin/env python3
"""Build the LoRA training file from the training labels: windows -> derived loop states -> rendered card.

    python build_train.py                  # final labels in train/labels/ -> train/train.jsonl
    python build_train.py --provisional    # labels straight from train/merged/ (before the audit), for a look
    python build_train.py --split test     # test gold -> test/test.jsonl (answer-key cards for score_vs_gold)
    python build_train.py --split dev      # dev gold -> dev/dev.jsonl (one row per dev case; LoRA validation loss)
    python build_train.py --style 2        # card style 2 (render_card.style2_cant) -> train/train_style2.jsonl
    python build_train.py --split dev --style 2   # -> dev/dev_style2.jsonl (the v1 files are left as they are)

Also writes baseline/prompts/lora_v2.txt, the same prompt as a prompt file, so run_baseline.py --adapter asks the
tuned model exactly what it was trained on.

Each row: {"case_id", "client", "note_idxs", "prompt", "card", "render"}. The prompt is the baseline v2 prompt with
its worked examples removed (the model should learn the card without few-shot help), with the case notes filled in.
Cards that still break a hard rule after rendering are left out and counted.

Missed contacts come from <split>/missed_contact/<client>.json (missed_contact.py) when present. Training windows
overlap by 6 notes, so after rendering a window is dropped when it shares 3+ Seen lines or its question with the
last window kept for that client, and each client keeps at most MAX_PER_CLIENT cards, spread over its notes.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
from collections import Counter

from common import BASELINE, DEV, TRAIN, load_notes, notes_block, read_jsonl, write_jsonl
from derive_case import derive, windows
from missed_contact import load as load_missed
from render_card import render

MAX_PER_CLIENT, MAX_SHARED_SEEN = 10, 3


def seen_lines(card: str) -> set[str]:
    return {l for l in card.split("\n") if l.startswith("- Note") and '"' in l and "may show" in l}


def question(card: str) -> str:
    return card.rsplit("To talk about:", 1)[-1].strip()


def dedupe_and_cap(rows: list[dict], cap: int = MAX_PER_CLIENT) -> tuple[list[dict], Counter]:
    """Drop near-duplicate neighbour windows, then keep at most `cap` per client, evenly spread."""
    out, stats = [], Counter()
    by: dict[int, list[dict]] = {}
    for r in rows:
        by.setdefault(r["client"], []).append(r)
    for c, rs in by.items():
        kept, shown = [], set()  # crisis items already on a kept card
        new_crisis = lambda r: set(r.get("render", {}).get("crisis", [])) - shown
        for r in sorted(rs, key=lambda r: r["note_idxs"][0]):
            if kept and not new_crisis(r) and (len(seen_lines(r["card"]) & seen_lines(kept[-1]["card"])) >= MAX_SHARED_SEEN
                                               or question(r["card"]) == question(kept[-1]["card"])):
                stats["near_duplicate"] += 1
                continue
            shown |= new_crisis(r)
            kept.append(r)
        if len(kept) > cap:
            # windows that are the first to show a crisis item stay; the rest are spread evenly over the notes
            must, seen_c = [], set()
            for i, r in enumerate(kept):
                if set(r.get("render", {}).get("crisis", [])) - seen_c:
                    must.append(i)
                    seen_c |= set(r["render"]["crisis"])
            must = must[:cap]
            rest = [i for i in range(len(kept)) if i not in must]
            k = cap - len(must)
            pick = set(must) | ({rest[round(j * (len(rest) - 1) / (k - 1))] for j in range(k)} if k > 1 else set(rest[:k]))
            stats["over_cap"] += len(kept) - len(pick)
            kept = [kept[i] for i in sorted(pick)]
        out += kept
    return out, stats


def training_template() -> str:
    s = (BASELINE / "prompts" / "v2_adjusted.txt").read_text(encoding="utf-8")
    start, end = s.index("Example 1\n"), s.index("Now do the same for these notes.")
    return s[:start] + s[end:].replace("Now do the same for these notes.", "Now write the card for these notes.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provisional", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--split", choices=["train", "dev", "test"], default="train")
    ap.add_argument("--style", type=int, choices=[1, 2], default=1, help="card style (render_card.render)")
    a = ap.parse_args()
    sfx = "" if a.style == 1 else f"_style{a.style}"
    notes_all = load_notes()
    template = training_template()
    (BASELINE / "prompts" / "lora_v2.txt").write_text(template, encoding="utf-8")
    if a.split in ("dev", "test"):
        SPL = DEV if a.split == "dev" else DEV.parent / "test"
        rows = []
        for case in read_jsonl(SPL / f"{a.split}_cases.jsonl"):
            lab = json.loads((SPL / "gold" / f"{case['case_id']}.json").read_text())
            notes = notes_all[case["client"]]
            idxs = [n["note_idx"] for n in case["notes"]]
            mc = load_missed(a.split, case["client"])
            card, info = render(derive(lab, idxs, notes, case["case_id"], sorted(mc) if mc is not None else None), notes, a.style)
            if info["hard_violations"]:
                print(case["case_id"], "skipped:", info["hard_violations"])
                continue
            rows.append({"case_id": case["case_id"], "client": case["client"], "note_idxs": idxs,
                         "prompt": template.replace("{notes}", notes_block(notes, idxs)), "card": card, "render": info,
                         "gold_source": lab.get("source")})
        write_jsonl(SPL / f"{a.split}{sfx}.jsonl", rows)
        print(f"wrote {a.split}/{a.split}{sfx}.jsonl: {len(rows)} cases")
        return
    if a.provisional:
        labels = [json.loads(p.read_text())["label"] for p in sorted((TRAIN / "merged").glob("*.json"))]
    else:
        labels = [json.loads(p.read_text()) for p in sorted((TRAIN / "labels").glob("*.json"))]
    rows, skipped, stats = [], Counter(), Counter()
    for lab in labels:
        c = lab["client"]
        notes = notes_all[c]
        mc = load_missed("train", c)
        stats["missed_from_regex"] += mc is None
        for k, idxs in enumerate(windows(sorted(notes))):
            case_id = f"{c}w{k}" if len(idxs) < len(notes) else str(c)
            case = derive(lab, idxs, notes, case_id, sorted(mc) if mc is not None else None)
            card, info = render(case, notes, a.style)
            if info["hard_violations"]:
                skipped[",".join(info["hard_violations"])] += 1
                continue
            stats["question_fallback"] += info["question_fallback"]
            stats["seen_none"] += info["n_seen"] == 0
            rows.append({"case_id": case_id, "client": c, "note_idxs": idxs,
                         "prompt": template.replace("{notes}", notes_block(notes, idxs)), "card": card, "render": info})
    n_rendered = len(rows)
    rows, dstats = dedupe_and_cap(rows)
    print(f"{n_rendered} windows rendered; dropped {dstats['near_duplicate']} near-duplicates and {dstats['over_cap']} over the "
          f"cap of {MAX_PER_CLIENT} per client; clients using the regex for missed contacts: {stats['missed_from_regex']}")
    out = TRAIN / (a.out or ("train_provisional.jsonl" if a.provisional else f"train{sfx}.jsonl"))
    write_jsonl(out, rows)
    if not a.provisional and not a.out:  # one readable file with every card
        md = [f"# Training cards (card style {a.style})", "", f"{len(rows)} cards from {len(labels)} clients (12-note windows, stride 6; near-duplicates dropped, "
              f"at most {MAX_PER_CLIENT} per client).", ""]
        for r in rows:
            md += [f"## Case {r['case_id']} (client {r['client']}, notes {r['note_idxs'][0]}-{r['note_idxs'][-1]})", "", r["card"], ""]
        (TRAIN / f"cards_preview{sfx}.md").write_text("\n".join(md), encoding="utf-8")
    print(f"wrote {out.name}: {len(rows)} cases from {len(labels)} clients; skipped {sum(skipped.values())} {dict(skipped)}; "
          f"question fallback {stats['question_fallback']}, cards with no Seen line {stats['seen_none']}")
    from check_cards import check_rows, count_report  # the automatic audit of every card
    for line in count_report(rows):
        print(line)
    cstats, problems = check_rows(rows, notes_all)
    print(f"check_cards: {cstats['seen_quotes']} Seen quotes in {cstats['cards']} cards checked against the notes: "
          + ("all OK" if not problems else f"{len(problems)} PROBLEMS (run check_cards.py)"))


if __name__ == "__main__":
    main()
