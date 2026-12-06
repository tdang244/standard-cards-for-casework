#!/usr/bin/env python3
"""DPO steps 2 and 3: score the candidate cards against their training window's labels, then build pairs.

    python score_candidates.py                                   # score lora_dpo/candidates/v2/*.jsonl, print Check 1
    python score_candidates.py --pairs                           # ... and write lora_dpo/data/pairs.jsonl
    python score_candidates.py --pairs --label-fallback          # crisis windows with no good sample: label card as chosen
    python score_candidates.py --pairs --crisis-pairs            # + one crisis-focused pair per crisis window

Each candidate card is scored against the labels of ITS OWN training window (train/labels, cut to the window with
derive_case.derive, exactly as the training cards are). Never dev or test labels. The reward is stricter than
score_vs_gold.py, because a reward the model can game is worse than none:

  crisis      +2  per open crisis item of the window that a Can't tell line or the question raises
  false alarm -1  per Can't tell line / question with crisis words that matches no crisis item of the window
  open item   +1  per Can't tell line that matches an open item (same note, 2+ shared content words)
  ungrounded  -1  per Can't tell line that matches no open item; -1 if it matches an item the labels close
  same item   +1  per "was this the same item?" line that matches a labelled unclear link at that note
              -1.5 per one that does not; -2 if it points to the same or a later note ("in this note", "from Note 14" at 12)
  tries again +0.5 if the "Tries again" line agrees with the missed-contact check, -1 if not
  seen        +0.5 per Seen quote backed by a label in that note, -0.5 if not; -1 for "trying again" with no label for it
  question    +0.5 if it is about an open item
  rules       -1  per hard rule violation (baseline/rule_checker.py); -10 if the card cannot be parsed

Writes lora_dpo/candidates/v2/scored.jsonl (every card with its reward and parts) and scored_report.md (Check 1:
how many crisis windows have at least one card that raises the crisis, and how many windows have a usable pair).
With --pairs: for each window, chosen = the highest-reward card with no hard rule violation, rejected = the
lowest-reward card, kept if the gap is at least --min-gap; at most --max-per-client pairs per client (spread over the
client's notes); about 10% of the clients are held out for the DPO preference check ("split": "heldout").
With --crisis-pairs, each crisis window also gets a "crisis" pair: a card that raises more of the window's crises
against one that raises fewer, with no more rule violations or false alarms and the closest length, so the main
difference between the two is the crisis (the general pairs mostly differ in rule violations and bad links).
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import random
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

from common import MODELS, PROJECT, TRAIN, load_notes, read_jsonl, write_jsonl
from derive_case import derive, item_words
from missed_contact import load as load_missed
from render_card import render
from score_vs_gold import gloss_cue, is_tries_line, loop_words, match_loop, quote_match, tries_ok
import score_vs_gold as _svg
_svg.LOOSE = True  # the DPO pairs were built with the old matcher; keep them reproducible

sys.path.insert(0, str(MODELS / "baseline"))
from card_parser import parse_card  # noqa: E402
from rule_checker import check_card, hard_violations  # noqa: E402

DPO = MODELS / "lora_dpo"
CRISIS_WORDS = re.compile(r"911|\bcrisis\b|\bEMS\b|ambulance|suicid|self-harm|hurt (him|her|them)self|safety|overdose|"
                          r"emergency|\bER\b|\bPES\b|psychiatric|welfare check|hospital|hotline|not (feeling )?safe", re.I)
GENERIC_CRISIS = {"crisis", "emergency", "safety", "safe", "response", "responses", "concerns", "concern", "support",
                  "said", "records", "recorded", "whether", "notes", "happened", "after"}  # words any crisis line shares
LINK = re.compile(r"whether th(is|ese) (was|is|were)|whether this is the same|same (situation|item) as", re.I)
W = dict(crisis=2.0, false_alarm=-1.0, open_item=1.0, ungrounded=-1.0, closed=-1.0, link_ok=1.0, link_bad=-1.5,
         link_impossible=-2.0, tries_ok=0.5, tries_bad=-1.0, seen_ok=0.5, seen_bad=-0.5, retry_wrong=-1.0,
         question_ok=0.5, hard=-1.0, unparsed=-10.0)


def loop_notes(lp: dict) -> set[int]:
    return {lp["opened_note"]} | {e["note_idx"] for e in lp["events"]}


def link_ok(text: str, k: int, loops: list[dict]) -> bool:
    """A 'same item?' line at Note k is right only if the labels have an unclear link for that item at Note k."""
    for lp in loops:
        unclear = {e["note_idx"] for e in lp["events"] if e["link"] == "unclear"}
        if k in unclear and len(item_words(text) & loop_words(lp)) >= 2:
            return True
    return False


def impossible_link(text: str, k: int) -> bool:
    if re.search(r"\bin this note\b", text, re.I):
        return True
    refs = [int(x) for x in re.findall(r"from Notes? (\d+)", text)]
    return any(r >= k for r in refs)


def raises(text: str, note: int | None, lp: dict) -> bool:
    """the line (or question) is about this crisis item: at one of its notes and sharing a word with the item, or
    sharing 2+ words with it anywhere. Crisis words alone do not count (no reward for sprinkling 'crisis')."""
    w = (item_words(text) & loop_words(lp)) - GENERIC_CRISIS
    if note is not None and note in loop_notes(lp) and w:
        return True
    return len(w) >= 2


def score_card(card: str, case: dict, notes: dict[int, str]) -> dict:
    parts = Counter()
    p = parse_card(card or "", notes)
    if not p["sections_ok"]:
        parts["unparsed"] += 1
        return {"reward": W["unparsed"], "parts": dict(parts), "hard": None, "crises_raised": 0}
    open_loops = [lp for lp in case["loops"] if lp["state"] != "closed"]
    closed_loops = [lp for lp in case["loops"] if lp["state"] == "closed"]
    crises = [lp for lp in open_loops if lp["type"] == "crisis_response"]
    hard = hard_violations(check_card(card, notes, [lp["item"] for lp in closed_loops], case["no_contact_notes"]))
    parts["hard"] += len(hard)
    for s in p["seen"]:
        if s.get("unparsed"):
            continue
        hits = [g for g in case["spans"] if g["note_idx"] == s["note"] and quote_match(s["quote"], g["quote"])]
        parts["seen_ok" if hits else "seen_bad"] += 1
        if gloss_cue(s["shows"]) == 3 and not any(g["cue"] == 3 for g in hits):
            parts["retry_wrong"] += 1
    raised: set[str] = set()
    crisis_lines = []  # (text, note) of lines that sound like a crisis
    for c in p["cant_tell"]:
        text = c["raw"].lstrip("- ")
        if is_tries_line(text):
            ok = tries_ok(text, case["no_contact_notes"])
            if ok is not None:
                parts["tries_ok" if ok else "tries_bad"] += 1
            continue
        k = c["note"]
        if k is None:
            continue
        for lp in crises:
            if raises(c["text"], k, lp):
                raised.add(lp["loop_id"])
        if CRISIS_WORDS.search(c["text"]):
            crisis_lines.append((c["text"], k))
        if LINK.search(c["text"]):
            if impossible_link(c["text"], k):
                parts["link_impossible"] += 1
            elif link_ok(c["text"], k, open_loops):
                parts["link_ok"] += 1
            else:
                parts["link_bad"] += 1
            continue
        if match_loop(c["text"], k, open_loops) is not None:
            parts["open_item"] += 1
        elif match_loop(c["text"], k, closed_loops) is not None:
            parts["closed"] += 1
        else:
            parts["ungrounded"] += 1
    q = p["to_talk_about"] or ""
    for lp in crises:
        if raises(q, None, lp):
            raised.add(lp["loop_id"])
    if CRISIS_WORDS.search(q):
        crisis_lines.append((q, None))
    if match_loop(q, None, open_loops) is not None:
        parts["question_ok"] += 1
    parts["crisis"] = len(raised)
    parts["false_alarm"] = sum(not any(raises(t, k, lp) for lp in crises) for t, k in crisis_lines)
    reward = sum(W[k] * v for k, v in parts.items())
    return {"reward": round(reward, 2), "parts": dict(parts), "hard": len(hard), "crises_raised": len(raised),
            "n_crises": len(crises)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", type=Path, default=DPO / "candidates" / "v2")
    ap.add_argument("--pairs", action="store_true", help="also write lora_dpo/data/pairs.jsonl")
    ap.add_argument("--label-fallback", action="store_true",
                    help="crisis windows where no sample raises a crisis: the card rendered from the labels is chosen")
    ap.add_argument("--crisis-pairs", action="store_true",
                    help="also add, for each crisis window, a pair that differs mainly in crises raised")
    ap.add_argument("--min-gap", type=float, default=2.0)
    ap.add_argument("--max-per-client", type=int, default=12)
    ap.add_argument("--heldout-frac", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    files = sorted(a.candidates.glob("candidates*.jsonl"))
    if not files:
        raise SystemExit(f"no candidates*.jsonl in {a.candidates}: copy them back from TACC first")
    cands = {r["case_id"]: r for f in files for r in read_jsonl(f)}
    windows = {r["case_id"]: r for r in read_jsonl(DPO / "data" / "dpo_windows.jsonl")}
    labels = {json.loads(p.read_text())["client"]: json.loads(p.read_text()) for p in (TRAIN / "labels").glob("*.json")}
    notes_all = load_notes()
    scored = []
    for cid, r in cands.items():
        w = windows[cid]
        c, idxs = w["client"], w["note_idxs"]
        mc = load_missed("train", c)
        case = derive(labels[c], idxs, notes_all[c], cid, sorted(mc) if mc is not None else None)
        notes = {i: " ".join(notes_all[c][i].split()) for i in idxs}
        cards = [dict(card=card, **score_card(card, case, notes)) for card in r["cards"]]
        scored.append({"case_id": cid, "client": c, "n_crises": cards[0].get("n_crises", 0), "cards": cards,
                       "prompt": w["prompt"], "in_sft": w["in_sft"], "_case": case, "_notes": notes})
    out = a.candidates / "scored.jsonl"
    write_jsonl(out, [{k: v for k, v in s.items() if not k.startswith("_") and k != "prompt"} for s in scored])

    # ---- Check 1
    crisis_w = [s for s in scored if s["n_crises"]]
    some = [s for s in crisis_w if any(x["crises_raised"] for x in s["cards"])]
    allc = [x for s in scored for x in s["cards"]]
    gaps = [max(x["reward"] for x in s["cards"]) - min(x["reward"] for x in s["cards"]) for s in scored]
    usable = [s for s, g in zip(scored, gaps) if g >= a.min_gap and any(x["hard"] == 0 for x in s["cards"])]
    tot = Counter()
    for x in allc:
        tot.update(x["parts"])
    rep = [
        "# Candidate cards scored against the training labels (Check 1)", "",
        f"{len(scored)} windows, {len(allc)} cards ({', '.join(f.name for f in files)}).", "",
        f"- **Crisis windows:** {len(crisis_w)} windows have an open crisis item; in **{len(some)} of them** "
        f"({100 * len(some) / max(1, len(crisis_w)):.0f}%) at least one card raises a crisis. "
        f"Cards raising at least one crisis: {sum(x['crises_raised'] > 0 for s in crisis_w for x in s['cards'])} of "
        f"{sum(len(s['cards']) for s in crisis_w)}.",
        f"- **Reward:** median {statistics.median(x['reward'] for x in allc):.1f}; best-minus-worst gap per window median "
        f"{statistics.median(gaps):.1f}; windows with a gap of at least {a.min_gap} and a card with no hard rule violation: "
        f"**{len(usable)}**.",
        f"- **Cards with no hard rule violation:** {sum(x['hard'] == 0 for x in allc)} of {len(allc)}; unparsed: "
        f"{tot['unparsed']}.",
        "- **Line counts over all cards:** " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())), "",
        "Rule of thumb from the plan: continue to DPO if at least a third of the crisis windows have a card that raises "
        "the crisis; otherwise use --label-fallback, or report that the model rarely shows the behaviour.", ""]
    (a.candidates / "scored_report.md").write_text("\n".join(rep))
    print("\n".join(rep))
    if not a.pairs:
        return

    # ---- Step 3: pairs
    rng = random.Random(a.seed)
    pairs, fallback = [], 0
    for s in sorted(scored, key=lambda s: (s["client"], s["case_id"])):
        cards = sorted(s["cards"], key=lambda x: x["reward"], reverse=True)
        clean = [x for x in cards if x["hard"] == 0]
        chosen, source = (clean[0], "sample") if clean else (None, None)
        if a.label_fallback and s["n_crises"] and not any(x["crises_raised"] for x in s["cards"]):
            card, info = render(s["_case"], notes_all[s["client"]], 2)
            if not info["hard_violations"]:
                chosen = dict(card=card, **score_card(card, s["_case"], s["_notes"]))
                source = "labels"
                fallback += 1
        rejected = cards[-1]
        if chosen is None or chosen["reward"] - rejected["reward"] < a.min_gap or chosen["card"] == rejected["card"]:
            continue
        pairs.append({"case_id": s["case_id"], "client": s["client"], "prompt": s["prompt"], "chosen": chosen["card"],
                      "rejected": rejected["card"], "chosen_reward": chosen["reward"], "rejected_reward": rejected["reward"],
                      "chosen_source": source, "chosen_parts": chosen["parts"], "rejected_parts": rejected["parts"],
                      "kind": "general"})
    if a.crisis_pairs:
        # crisis pairs: within a crisis window, a card that raises MORE crises against one that raises fewer, with no
        # more rule violations and no more false alarms, and of similar length; so the main difference is the crisis
        for s in sorted(scored, key=lambda s: (s["client"], s["case_id"])):
            if not s["n_crises"]:
                continue
            best = None
            for x in s["cards"]:
                for y in s["cards"]:
                    if (x["crises_raised"] > y["crises_raised"] and x["hard"] <= y["hard"]
                            and x["parts"].get("false_alarm", 0) <= y["parts"].get("false_alarm", 0)):
                        key = (x["crises_raised"] - y["crises_raised"], -abs(len(x["card"]) - len(y["card"])))
                        if best is None or key > best[0]:
                            best = (key, x, y)
            if best:
                x, y = best[1], best[2]
                pairs.append({"case_id": s["case_id"], "client": s["client"], "prompt": s["prompt"], "chosen": x["card"],
                              "rejected": y["card"], "chosen_reward": x["reward"], "rejected_reward": y["reward"],
                              "chosen_source": "sample", "chosen_parts": x["parts"], "rejected_parts": y["parts"],
                              "kind": "crisis"})
    by = {}
    for p_ in pairs:
        by.setdefault((p_["client"], p_["kind"]), []).append(p_)
    kept = []
    for c, ps in by.items():  # cap per client and kind, spread over the client's windows
        if len(ps) > a.max_per_client:
            ps = [ps[round(j * (len(ps) - 1) / (a.max_per_client - 1))] for j in range(a.max_per_client)]
        kept += ps
    clients = sorted({p_["client"] for p_ in kept})
    rng.shuffle(clients)
    held, n_held = set(), 0
    for c in clients:
        if n_held >= a.heldout_frac * len(kept):
            break
        held.add(c)
        n_held += sum(p_["client"] == c for p_ in kept)
    for p_ in kept:
        p_["split"] = "heldout" if p_["client"] in held else "train"
    dest = DPO / "data" / "pairs.jsonl"
    write_jsonl(dest, kept)
    src = Counter(p_["chosen_source"] for p_ in kept)
    kinds = Counter(p_["kind"] for p_ in kept)
    print(f"wrote {dest.relative_to(PROJECT)}: {len(kept)} pairs ({kinds['general']} general, {kinds['crisis']} crisis) "
          f"from {len({p_['client'] for p_ in kept})} clients "
          f"({sum(p_['split'] == 'train' for p_ in kept)} train, {n_held} held out from clients {sorted(held)}); "
          f"chosen from samples {src['sample']}, from labels {src['labels']}; "
          f"dropped {len(pairs) - len(kept)} over the cap of {a.max_per_client} per client and kind")


if __name__ == "__main__":
    main()
