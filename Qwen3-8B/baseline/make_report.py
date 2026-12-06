#!/usr/bin/env python3
"""Turn predictions.jsonl into one readable markdown report (local, standard library only).

    python make_report.py results/predictions.jsonl --cases data/pilot_cases.jsonl --output results/report.md

Per client: the numbered notes, then each prompt's card with a plain-language check list.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPT_ORDER = ["v0_minimal", "v1_user_draft", "v2_adjusted", "v3_three_examples"]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def where_found(quote: str, notes: dict[int, str]) -> list[int]:
    return [i for i, t in notes.items() if _norm(quote) in _norm(t)]


def check_lines(row: dict, notes: dict[int, str]) -> list[str]:
    p = row["parsed"]
    f = p["flags"]
    out = []
    if row.get("hit_max_new_tokens"):
        out.append(f"- CUT OFF at {row['n_new_tokens']} new tokens, so the card is incomplete")
    out.append(f"- All four sections found: {'yes' if f['sections_ok'] else 'NO'}")
    out.append(f"- Lines: {f['n_seen']} Seen (cap 5){'' if f['seen_within_cap'] else ' OVER CAP'}, "
               f"{f['n_cant_tell']} Can't tell (cap 4){'' if f['cant_tell_within_cap'] else ' OVER CAP'}")
    out.append(f"- Exactly one question: {'yes' if f['one_to_talk_about'] and f['question_is_single'] else 'NO'}")
    for s in p["seen"]:
        if s.get("unparsed"):
            out.append(f"- Seen line not in the expected format: `{s['raw'][:90]}`")
        elif not s.get("note_exists", True):
            out.append(f"- Note {s['note']} does not exist: \"{s['quote'][:80]}\"")
        elif not s.get("quote_exact"):
            elsewhere = where_found(s["quote"], {i: t for i, t in notes.items() if i != s["note"]})
            if s.get("quote_exact_ignoring_case_and_space"):
                out.append(f"- Quote differs only in case or spacing (Note {s['note']}): \"{s['quote'][:80]}\"")
            elif elsewhere:
                out.append(f"- WRONG NOTE NUMBER: cited Note {s['note']} but the words are in Note {elsewhere[0]}: "
                           f"\"{s['quote'][:80]}\"")
            else:
                out.append(f"- Quote not found word for word in Note {s['note']} (reworded?): \"{s['quote'][:100]}\"")
    for c in p["cant_tell"]:
        if c["note"] is not None and c["note"] not in notes:
            out.append(f"- Can't tell cites a note that does not exist: Note {c['note']}")
        else:
            later = [int(n) for n in re.findall(r"notes? (\d+)", c["text"]) if c["note"] is not None and int(n) > c["note"]]
            if later:
                out.append(f"- Can't tell on Note {c['note']} mentions later note(s) {later}: \"{c['text'][:80]}\"")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--cases", type=Path, default=HERE / "data" / "pilot_cases.jsonl")
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    rows = [json.loads(line) for line in args.predictions.read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = {c["case_id"]: c for c in map(json.loads, args.cases.read_text(encoding="utf-8").splitlines())}
    run_json = args.predictions.with_name("run.json")
    run = json.loads(run_json.read_text(encoding="utf-8")) if run_json.exists() else {}

    md = ["# Baseline cards: Standard 6 (Qwen3-8B, non-thinking, greedy)", ""]
    if run:
        md += [f"Job {run.get('slurm_job_id')}, model snapshot `{str(run.get('model_snapshot'))[:8]}`, {run.get('gpu')}. "
               f"{len(rows)} cards.", ""]

    # prompts used, verbatim (warn if a file changed since the run)
    md += ["## Prompts used", "",
           "Each prompt is shown as it is saved in `prompts/`; `{notes}` is replaced by the client's numbered notes at run time.", ""]
    for name in dict.fromkeys(r["prompt"] for r in rows):
        path = HERE / "prompts" / f"{name}.txt"
        if not path.exists():
            md += [f"### {name}", "", "(prompt file not found)", ""]
            continue
        text = path.read_text(encoding="utf-8")
        stale = run.get("prompt_sha256", {}).get(name)
        changed = stale is not None and stale != hashlib.sha256(path.read_bytes()).hexdigest()
        md += [f"### {name}", ""]
        if changed:
            md += ["WARNING: this file has changed since the run, so the text below may not be what the model saw.", ""]
        md += ["```", text.rstrip(), "```", ""]

    # summary table
    md += ["## Summary", "", "| Prompt | Client | Complete | Seen | Can't tell | Quotes exact | Notes |", "|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (PROMPT_ORDER.index(r["prompt"]) if r["prompt"] in PROMPT_ORDER else 99, r["case_id"])):
        if "parsed" not in r:
            md.append(f"| {r['prompt']} | {r['case_id']} | no | | | | {r.get('error')} |")
            continue
        f = r["parsed"]["flags"]
        note = "cut off" if r.get("hit_max_new_tokens") else ""
        qe = {True: "yes", False: "no", None: "n/a"}[f["all_quotes_exact"]]
        md.append(f"| {r['prompt']} | {r['case_id']} | {'yes' if f['sections_ok'] else 'no'} | "
                  f"{f['n_seen']}{'*' if not f['seen_within_cap'] else ''} | "
                  f"{f['n_cant_tell']}{'*' if not f['cant_tell_within_cap'] else ''} | {qe} | {note} |")
    md += ["", "`*` = over the line cap (5 Seen, 4 Can't tell).", ""]

    for cid in dict.fromkeys(r["case_id"] for r in rows):
        case = cases[cid]
        notes = {n["note_idx"]: " ".join(n["text"].split()) for n in case["notes"]}
        md += [f"## Client {cid} ({len(notes)} notes)", "", "<details><summary>Show the notes</summary>", ""]
        md += [f"**[{i}]** {t}\n" for i, t in notes.items()]
        md += ["</details>", ""]
        for r in sorted((r for r in rows if r["case_id"] == cid),
                        key=lambda r: PROMPT_ORDER.index(r["prompt"]) if r["prompt"] in PROMPT_ORDER else 99):
            md += [f"### {r['prompt']}", ""]
            if "parsed" not in r:
                md += [f"Not run: {r.get('error')}", ""]
                continue
            md += ["```", r["card"].strip(), "```", "", "**Checks**", ""]
            md += check_lines(r, notes) + [""]

    out = args.output or args.predictions.with_name("report.md")
    out.write_text("\n".join(md), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
