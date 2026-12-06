#!/usr/bin/env python3
"""Score model cards against the dev gold labels: is the content right, not just the format.

    python score_vs_gold.py ../../Qwen3-8B/lora/results/eval-<id>/tuned ../../Qwen3-8B/lora/results/eval-<id>/base_same_prompt \
                            ../../Qwen3-8B/lora/results/eval-<id>/base_v2 [--split dev] [--gold-cards-too]

Gold = the dev gold labels (data_pipeline/dev/gold/<case>.json), cut to the case window exactly as the gold cards are
(derive_case.derive). A gold card shows only 3-5 of the many labelled quotes and 4 of the open items, so a model
line is checked against all the gold labels, not only against the gold card:

Seen lines
  supported      the quote overlaps a gold span in the same note (same text, one inside the other, or 50%+ of words)
  clear          ... and that span is a clear one (not borderline)
  cue agrees     for supported lines whose "may show ..." gloss names a cue (keyword match, approximate): the gold
                 span at that quote has that cue
  retry wrong    the gloss says trying again after no contact, but no gold cue-3 span supports it (the teammate's
                 "clothing voucher read as trying again" error)
  gold-card hit  share of the gold card's Seen lines that the model also cites (one of several right answers)
Can't tell lines
  grounded       the line names Note k and matches an item the gold labels leave open (opened or mentioned in
                 Note k, 2+ shared content words); "closed" = it matches an item the gold labels close
  tries-again ok the "Tries again after no contact" line agrees with the missed-contact check
  gold-card hit  share of the gold card's open items that the model also raises
  crisis shown   of the open crisis responses on gold cards, how many the model raises (Can't tell or question)
To talk about
  open item      the question matches an item the gold labels leave open (2+ shared content words)
  same as gold   it matches the item the gold card's question is about

Writes gold_scores.md (and gold_scores.csv, one row per case) in each run folder and prints the comparison.
--gold-cards-too scores the gold cards themselves first: a check that the matching works (should be near 100%).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from common import CUES, MODELS, PROJECT, DATA_PIPELINE, load_notes, read_jsonl
from derive_case import derive, item_words as _item_words

# Words every card line or item description uses ("the notes do not say whether ...", "What happened with ...").
# Without this, two of them were enough to match a line to an unrelated item (fixed 2026-11-24; the old matcher's
# numbers are kept in lora_dpo/results_test/gold_scores_test_loose.md). --loose restores the old behaviour.
GENERIC = {"what", "happened", "happen", "whether", "does", "did", "have", "been", "about", "after", "before", "still",
           "there", "they", "were", "which", "where", "stand", "stands", "records", "recorded", "written", "said", "says",
           "next", "steps", "step", "since", "these", "those", "when", "then", "also", "them", "will", "would", "could",
           "show", "shows", "between", "across", "know", "more", "some", "without", "name", "named", "later"}
LOOSE = False


def item_words(text: str) -> set[str]:
    w = _item_words(text)
    return w if LOOSE else w - GENERIC
from missed_contact import load as load_missed

sys.path.insert(0, str(MODELS / "baseline"))
from card_parser import parse_card  # noqa: E402

CUE_WORDS = [  # first match wins; order matters (retry and plan change before the generic ones)
    (3, re.compile(r"try(ing)? again|retr(y|ies)|after (a |the )?(missed|failed|no) contact|re-?contact|no answer|"
                   r"unanswered|call(ing)? back after|reach(ing)? out again", re.I)),
    (4, re.compile(r"adapt|chang\w* (to )?the plan|plan change|adjust\w*|amend|changing plans|new plan", re.I)),
    (5, re.compile(r"planning with|plans? with the client|client'?s?( own)? (choice|goal|preference|decision)|"
                   r"client (chose|picked|decided)|collaborat", re.I)),
    (6, re.compile(r"who does what|assign\w*|step for the client|client'?s? (own )?step|responsib|role|"
                   r"(a|the) (specific )?step (for|to)", re.I)),
    (2, re.compile(r"follow\w* up|check\w* (on|in on|the status)|status|earlier|pending|monitor", re.I)),
    (1, re.compile(r"next (step|appointment|visit|check)|set\w*|schedul\w*|appointment|return visit", re.I)),
]
CRISIS_WORDS = re.compile(r"911|crisis|EMS|ambulance|suicid|self-harm|hurt (him|her|them)self|safety|overdose|emergency", re.I)


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def quote_match(q: str, span_q: str) -> bool:
    a, b = norm(q), norm(span_q)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    wa, wb = set(a.split()), set(b.split())
    return len(wa & wb) >= 0.5 * min(len(wa), len(wb))


def gloss_cue(shows: str) -> int | None:
    for c, rx in CUE_WORDS:
        if rx.search(shows or ""):
            return c
    return None


def loop_words(lp: dict) -> set:
    text = " ".join([lp["item"], lp.get("recorded", ""), lp.get("unknown", ""), lp.get("opened_quote", "")] +
                    [e.get("recorded", "") + " " + e.get("quote", "") for e in lp["events"]])
    return item_words(text)


def match_loop(text: str, note: int | None, loops: list[dict], need: int = 2):
    """best loop for a line: same note (opening or a mention) when a note is given; 2+ shared content words."""
    w = item_words(text)
    best, score = None, 0
    for lp in loops:
        if note is not None and note not in {lp["opened_note"]} | {e["note_idx"] for e in lp["events"]}:
            continue
        s = len(w & loop_words(lp))
        if s > score:
            best, score = lp, s
    return best if score >= need else None


def is_tries_line(text: str) -> bool:
    return text.lower().lstrip("- ").startswith(CUES[3][0].lower())


def tries_ok(text: str, missed: list[int]) -> bool | None:
    t = text.lower()
    if "no missed contact" in t:
        return not missed
    m = re.search(r"notes? (\d+) records? a missed contact", t)
    if m:
        return int(m.group(1)) in missed
    return None


def score_case(card: str, case: dict, notes: dict[int, str], gold_card: dict | None) -> dict:
    p = parse_card(card or "", notes)
    spans, loops = case["spans"], case["loops"]
    open_loops = [lp for lp in loops if lp["state"] != "closed"]
    closed_loops = [lp for lp in loops if lp["state"] == "closed"]
    r = {"sections_ok": p["sections_ok"]}
    # --- Seen
    seen = [s for s in p["seen"] if not s.get("unparsed")]
    r["n_seen"] = len(p["seen"])
    sup = clear = cue_n = cue_ok = retry_claims = retry_wrong = 0
    model_seen_keys = []
    for s in seen:
        hits = [g for g in spans if g["note_idx"] == s["note"] and quote_match(s["quote"], g["quote"])]
        model_seen_keys.append((s["note"], s["quote"]))
        c = gloss_cue(s["shows"])
        if c == 3:
            retry_claims += 1
            retry_wrong += not any(g["cue"] == 3 for g in hits)
        if hits:
            sup += 1
            clear += any(g["strength"] == "clear" for g in hits)
            if c is not None:
                cue_n += 1
                cue_ok += any(g["cue"] == c for g in hits)
    r.update(seen_supported=sup, seen_clear=clear, cue_n=cue_n, cue_ok=cue_ok, retry_claims=retry_claims,
             retry_wrong=retry_wrong, n_seen_parsed=len(seen))
    # --- Can't tell
    cant = p["cant_tell"]
    r["n_cant"] = len(cant)
    grounded = closed = item_lines = 0
    tries_n = tries_good = 0
    raised = []
    for c in cant:
        text = c["raw"].lstrip("- ")
        if is_tries_line(text):
            ok = tries_ok(text, case["no_contact_notes"])
            if ok is not None:
                tries_n += 1
                tries_good += ok
            continue
        if c["note"] is None:  # "Plans with the client: nothing in these notes fits" and the like
            continue
        item_lines += 1
        lp = match_loop(c["text"], c["note"], open_loops)
        if lp is not None:
            grounded += 1
            raised.append(lp["loop_id"])
        elif match_loop(c["text"], c["note"], closed_loops) is not None:
            closed += 1
    q = p["to_talk_about"] or ""
    q_loop = match_loop(q, None, open_loops)
    r.update(cant_item_lines=item_lines, cant_grounded=grounded, cant_closed=closed, tries_n=tries_n, tries_ok=tries_good,
             question=bool(q), question_open=q_loop is not None)
    # --- against the gold card
    if gold_card is not None:
        g_seen = [(s["note"], s["quote"]) for s in gold_card["seen"] if not s.get("unparsed")]
        r["gold_seen_n"] = len(g_seen)
        r["gold_seen_hit"] = sum(any(n == m and quote_match(qq, mq) for m, mq in model_seen_keys) for n, qq in g_seen)
        g_loops = []
        for c in gold_card["cant_tell"]:
            if c["note"] is not None and not is_tries_line(c["raw"].lstrip("- ")):
                lp = match_loop(c["text"], c["note"], open_loops)
                if lp is not None:
                    g_loops.append(lp)
        q_raised = {q_loop["loop_id"]} if q_loop else set()
        r["gold_cant_n"] = len(g_loops)
        r["gold_cant_hit"] = sum(lp["loop_id"] in raised for lp in g_loops)
        crisis = [lp for lp in g_loops if lp["type"] == "crisis_response"]
        r["crisis_n"] = len(crisis)
        r["crisis_hit"] = sum(lp["loop_id"] in set(raised) | q_raised for lp in crisis)
        gq = match_loop(gold_card["to_talk_about"] or "", None, open_loops)
        r["gold_q_loop"] = gq is not None
        r["same_q"] = gq is not None and q_loop is not None and gq["loop_id"] == q_loop["loop_id"]
    return r


def pct(a, b):
    return f"{100 * a / b:.0f}% ({a}/{b})" if b else "n/a"


ROWS = [  # (label, numerator, denominator, higher is better)
    ("Seen: quote supported by a gold label", "seen_supported", "n_seen_parsed", True),
    ("Seen: ... by a clear gold label", "seen_clear", "n_seen_parsed", True),
    ("Seen: cue agrees with the gold label (approx.)", "cue_ok", "cue_n", True),
    ("Seen: 'trying again' with no gold retry", "retry_wrong", "retry_claims", False),
    ("Seen: gold card's lines also cited", "gold_seen_hit", "gold_seen_n", True),
    ("Can't tell: line is a gold open item", "cant_grounded", "cant_item_lines", True),
    ("Can't tell: line is an item gold closes", "cant_closed", "cant_item_lines", False),
    ("Can't tell: 'Tries again' line correct", "tries_ok", "tries_n", True),
    ("Can't tell: gold card's items also raised", "gold_cant_hit", "gold_cant_n", True),
    ("Crisis on the gold card also raised", "crisis_hit", "crisis_n", True),
    ("Question: about a gold open item", "question_open", "question", True),
    ("Question: same item as the gold question", "same_q", "gold_q_loop", True),
]


def table(results: dict[str, list[dict]]) -> str:
    names = list(results)
    out = ["| measure | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for label, num, den, _ in ROWS:
        cells = []
        for n in names:
            rs = results[n]
            cells.append(pct(sum(int(r.get(num, 0)) for r in rs), sum(int(r.get(den, 0)) for r in rs)))
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--gold-cards-too", action="store_true")
    ap.add_argument("--loose", action="store_true", help="old matcher (generic words count toward a match)")
    ap.add_argument("--out", type=Path, default=None, help="write the comparison table here instead of into each run folder")
    a = ap.parse_args()
    global LOOSE
    LOOSE = a.loose
    notes_all = load_notes()
    cases, gold_cards = {}, {}
    for c in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}_cases.jsonl"):
        lab = json.loads((DATA_PIPELINE / a.split / "gold" / f"{c['case_id']}.json").read_text())
        notes = notes_all[c["client"]]
        idxs = [n["note_idx"] for n in c["notes"]]
        mc = load_missed(a.split, c["client"])
        cases[c["case_id"]] = (derive(lab, idxs, notes, c["case_id"], sorted(mc) if mc is not None else None),
                               {i: " ".join(notes[i].split()) for i in idxs})
    for row in read_jsonl(DATA_PIPELINE / a.split / f"{a.split}.jsonl"):
        gold_cards[row["case_id"]] = row["card"]
    results = {}
    if a.gold_cards_too:
        results["gold cards"] = [score_case(gold_cards[cid], case, notes, parse_card(gold_cards[cid], notes))
                                 for cid, (case, notes) in cases.items() if cid in gold_cards]
    for run in a.runs:
        preds = {str(r["case_id"]): r for r in read_jsonl(run / "predictions.jsonl")}
        rs = []
        for cid, (case, notes) in cases.items():
            if cid not in preds:
                continue
            card = preds[cid].get("final_card") or preds[cid].get("card")
            g = parse_card(gold_cards[cid], notes) if cid in gold_cards else None
            rs.append({"case_id": cid, **score_case(card, case, notes, g)})
        name = run.name if [r.name for r in a.runs].count(run.name) == 1 else f"{run.resolve().parents[2].name}/{run.name}"
        results[name] = rs
        with open(run / "gold_scores.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0]))
            w.writeheader()
            w.writerows(rs)
    md = (f"# Cards vs. {a.split} gold labels\n\n{len(cases)} cases. Counts are pooled over all cards. "
          f"Matching is automatic (quote overlap, note number, shared content words); see score_vs_gold.py.\n\n"
          + table(results) + "\n")
    if a.out:
        a.out.write_text(md)
    else:
        for run in a.runs:
            (run / "gold_scores.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
