#!/usr/bin/env python3
"""Offline tests for the data pipeline (no model calls). python test_pipeline.py"""

from __future__ import annotations

import copy
import json

from auto_checks import check_label, failing_refs
from common import PIPELINE, load_notes, notes_mentioned
from derive_case import derive, windows
from collections import Counter

from merge_drafts import chosen, make_items, provisional_label
from render_card import render
from rule_checker import check_card, hard_violations
from sheets import loop_rows, note_rows, rows_to_labels

NOTES = load_notes()
N10 = NOTES[10]
L10 = json.loads((PIPELINE / "fixtures" / "client10_labels.json").read_text())
FAILS = []


def ok(cond: bool, name: str) -> None:
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def test_windows() -> None:
    ok(windows(list(range(5))) == [list(range(5))], "short history is one case")
    w = windows(list(range(30)))
    ok(all(len(x) == 12 for x in w) and w[-1][-1] == 29 and w[0][0] == 0, "windows of 12 cover first and last note")
    ok(notes_mentioned("from Notes 3 and 4") == [3, 4] and notes_mentioned("Note 6: x") == [6], "note references parsed")


def test_derive() -> None:
    full = derive(L10, sorted(N10), N10)
    st = {lp["loop_id"]: lp["state"] for lp in full["loops"]}
    ok(st == {"L1": "closed", "L2": "ambiguous", "L3": "monitored-open", "L4": "silent-open", "L5": "silent-open"},
       "Client 10 loop states")
    win = derive(L10, list(range(0, 4)), N10)  # notes 0-3: note 3 is last, so loops opened there are excluded
    ok(all(lp["opened_note"] != 3 for lp in win["loops"]), "terminal-note rule in a window")
    win2 = derive(L10, list(range(0, 6)), N10)  # note 6 (clothing provided) is outside: pickup request only monitored
    ok({lp["loop_id"]: lp["state"] for lp in win2["loops"]}.get("L2") == "monitored-open", "event outside the window is ignored")
    s2 = next(s for s in derive(L10, list(range(2, 8)), N10)["spans"] if s["note_idx"] == 2)
    ok("Note 1" not in s2["shows"], "'shows' pointing outside the window falls back to the default wording")


def test_render() -> None:
    card, info = render(derive(L10, sorted(N10), N10), N10)
    ok(not info["hard_violations"] and not hard_violations(check_card(card, N10)), "Client 10 card passes rule_checker")
    ok("Note 6: records clothing provided from the closet; it does not say whether this was the clothing closet pickup request" in card,
       "link-not-established line for the clothing")
    ok("laundry voucher as still pending; the notes do not say whether it was approved or received" in card,
       "outcome-not-written line for the laundry voucher")
    ok("Tries again after no contact: no missed contact is written" in card, "cue-not-shown line kept when goods were provided")
    seen_notes = [int(l.split()[2].rstrip(":")) for l in card.splitlines() if l.startswith("- Note") and '"' in l and "may show" in l]
    ok(min(seen_notes) <= 4 and max(seen_notes) >= 10 and len(set(seen_notes)) == len(seen_notes), "Seen spread across the case, one per note")
    ok("clinic appointment" not in card.split("Can't tell:")[1].split("To talk about")[0], "closed loop not under Can't tell")
    bad = card.replace("- Tries again after no contact: no missed contact is written in these notes",
                       "- Note 1: records the clinic appointment set up; the notes do not say what the clinic found")
    codes = [v["code"] for v in hard_violations(check_card(bad, N10, ["the clinic appointment"]))]
    ok("cant_tell_contradicts_labels" in codes, "cant_tell_contradicts_labels fires on a closed item")


def test_auto_checks() -> None:
    lab = {"spans": [
        {"note_idx": 6, "quote": "Provided clothing from closet.", "cue": 3, "strength": "clear", "shows": "x"},
        {"note_idx": 3, "quote": "set up a pickup request for basic items", "cue": 1, "strength": "clear", "shows": "x"},
        {"note_idx": 3, "quote": "set up a pick-up request", "cue": 1, "strength": "clear", "shows": "x"}],
        "loops": [{"item": "x", "type": "request", "opened_note": 13, "opened_quote": "Crisis substance use and acute episode",
                   "recorded": "x", "unknown": "y", "question": "Does it?", "events": []}]}
    codes = {(x["ref"], x["code"]) for x in check_label(lab, N10, 13)}
    ok((("span", 0), "retry_without_no_contact") in codes and (("span", 0), "provision_as_cue") in codes, "goods as retry caught")
    ok((("span", 2), "quote_not_verbatim") in codes and not any(r == ("span", 1) for r, _ in codes), "reworded quote caught, exact one passes")
    ok((("loop", 0), "opened_in_last_note") in codes, "loop in the last note caught")
    ok(not failing_refs(check_label(L10, N10, 13)), "Client 10 fixture passes the auto checks")


def test_merge() -> None:
    bad = copy.deepcopy(L10)
    bad["spans"].append({"note_idx": 6, "quote": "Provided clothing from closet.", "cue": 3, "strength": "clear", "shows": "x"})
    items = make_items(bad, N10, 13)
    tiers = Counter(it["tier"] for it in items)
    ok(tiers["review"] == 1 and tiers["single"] == len(L10["spans"]) + len(L10["loops"]), "failing item goes to review, the rest are single")
    rev = next(it for it in items if it["tier"] == "review")
    ok("retry_without_no_contact" in rev["why"], "review item records the failed check")
    lab = provisional_label("10", 10, items)
    ok(len(lab["spans"]) == len(L10["spans"]) and len(lab["loops"]) == len(L10["loops"]), "provisional label = draft minus failing items")
    ok(chosen(rev) is None and chosen(items[0]) == items[0]["version"], "chosen() keeps single, leaves out review")


def test_batch_helpers() -> None:
    from draft_labels import read_clients_file, units
    ids = read_clients_file(PIPELINE.parent / "train" / "batch1_clients.txt")
    ok(len(ids) == 30 == len(set(ids)) and not {61, 82, 62, 86} & set(ids), "batch file: 30 clients, no giant ones")
    us = units("train", ids)
    ok(all(u["client"] in ids for u in us) and len(us) == 90, "batch has 90 drafting units")
    ok(len(units("train", [38], chunk=8)) == 3 and units("train", [38], chunk=8)[0]["unit_id"] == "38k8c0", "smaller chunks get their own unit ids")


def test_repairs() -> None:
    from repair_review import RULE_DROPS, acceptable, closest_passage, fails
    t = N10[3]
    ok(closest_passage("set up a pick-up request for basic items", t) == "set up a pickup request for basic items",
       "difflib repair finds the exact passage for a near-copy")
    ok(closest_passage("arranged a moving truck for Saturday", t) is None, "difflib repair rejects a quote not in the note")
    ok(acceptable("set up a pickup request for basic items", t) and not acceptable("set up a pickup request", N10[6])
       and not acceptable(" ".join(t.split()[:25]), t), "model answers must be exact and under 20 words")
    bad = {"note_idx": 6, "quote": "Provided clothing from closet.", "cue": 3, "strength": "clear", "shows": "x"}
    ok({x["code"] for x in fails("span", bad, N10, 13)} & RULE_DROPS, "a retry with no missed contact is a rule drop")
    from rule_checker import NO_CONTACT
    ok(bool(NO_CONTACT.search("shared they have not been able to reach client this week")), "widened missed-contact rule")


def test_check_cards_and_wording() -> None:
    from check_cards import DOUBLED, check_rows
    from render_card import name_the_item
    ok(bool(DOUBLED.search("signed in Note 64 from Note 64")) and not DOUBLED.search("from Notes 3 and 4"), "doubled phrase caught")
    case = derive(L10, sorted(N10), N10)
    card, _ = render(case, N10)
    row = {"case_id": "10", "client": 10, "note_idxs": sorted(N10), "card": card}
    ok(not check_rows([row], NOTES)[1], "check_cards passes the Client 10 card")
    broken = dict(row, card=card.replace("set up a checklist in the text thread", "set up a check-list in the text thread"))
    ok(any("not exact" in x for x in check_rows([broken], NOTES)[1]), "check_cards catches a quote not in the note")
    ok(name_the_item("whether it was submitted or approved", "the housing application", "the missing sections finished")
       == "whether the housing application was submitted or approved", "outcome line names the item")
    ok(name_the_item("whether the items were picked up", "the pickup request", "a pickup request") == "whether the items were picked up",
       "outcome line left alone when the item is already named")


def test_extended_splits() -> None:
    from common import DEV, SPLITS, TEST, read_jsonl
    from extend_splits import pick_windows
    ok(pick_windows(41, [(22, 33)], 2) == [(0, 11)], "pick_windows takes only what fits and never overlaps")
    ok(pick_windows(100, [], 3) == [(0, 11), (44, 55), (88, 99)], "a fresh client gets evenly spaced windows")
    sp = json.loads(SPLITS.read_text())
    for split, path, n in (("test", TEST / "test_cases.jsonl", 40), ("dev", DEV / "dev_cases.jsonl", 20)):
        cases = read_jsonl(path)
        ok(len(cases) == n and len({c["case_id"] for c in cases}) == n, f"{split} has {n} distinct cases")
        seen = {}
        clash = False
        for c in cases:
            idx = {x["note_idx"] for x in c["notes"]}
            clash |= bool(seen.get(c["client"], set()) & idx)
            seen.setdefault(c["client"], set()).update(idx)
        ok(not clash, f"no note is in two {split} cases")
        ok(all(c["client"] in sp[f"{split}_clients"] for c in cases), f"{split} cases only use {split} clients")
    ok(not {61, 62, 82, 86} & set(sp["train_clients"]), "moved clients are out of train")


def test_opus_review_build() -> None:
    from review_opus import build_case
    case = {"case_id": "10", "client": 10, "notes": [{"note_idx": i, "text": t} for i, t in sorted(N10.items())]}
    merged = {"items": make_items(L10, N10, 13)}
    same = build_case(case, merged, {"labels": {**copy.deepcopy(L10), "changes": []}}, N10)
    ok(not same["note_flags"] and not same["loop_flags"] and same["stats"].get("spans_changed", 0) == 0,
       "identical review: nothing flagged")
    op = copy.deepcopy(L10)
    removed = op["spans"].pop(0)
    op["spans"].append({"note_idx": 6, "quote": "Provided clothing from closet.", "cue": 3, "strength": "clear", "shows": "x"})
    op["loops"][0]["events"] = []
    op["changes"] = [{"note_idx": removed["note_idx"], "what": "removed span", "reason": "test"}]
    r = build_case(case, merged, {"labels": op}, N10)
    ok(str(removed["note_idx"]) in r["note_flags"] and any("removed" in x for x in r["note_flags"][str(removed["note_idx"])]),
       "a span Opus removed flags its note")
    ok(any("failed a check" in x for x in r["note_flags"].get("6", [])) and not any(s["note_idx"] == 6 and s["cue"] == 3 for s in r["label"]["spans"]),
       "an Opus label that fails a check is left out and flagged")
    ok(r["loop_flags"] and r["stats"]["loops_changed"] == 1, "changed loop events flag the loop")


def test_plants_undone() -> None:
    import random
    from make_sheets import plant
    from sheets_to_gold import undo_plants
    lab = copy.deepcopy(L10)
    for k, lp in enumerate(lab["loops"]):
        lp["loop_id"] = f"L{k + 1}"
    planted, key = plant(lab, random.Random(1), 0.5)
    ok(bool(key) and planted != lab, "plants change the label")
    undo_plants(planted, key)
    strip = lambda l: (sorted((s["note_idx"], s["cue"], s["quote"]) for s in l["spans"]),
                       sorted((e["note_idx"], e["stage"], e["link"]) for lp in l["loops"] for e in lp["events"]))
    ok(strip(planted) == strip(lab), "uncaught plants are put back before the gold labels")


def test_sheets_roundtrip() -> None:
    case = {"case_id": "10", "client": 10, "notes": [{"note_idx": i, "text": t} for i, t in sorted(N10.items())]}
    back = rows_to_labels(note_rows(case, L10), loop_rows("10", L10))["10"]
    key = lambda s: (s["note_idx"], s["cue"], s["quote"], s["strength"])
    ok(sorted(map(key, back["spans"])) == sorted(map(key, L10["spans"])), "sheet round trip keeps spans")
    ok([(l["opened_note"], len(l["events"])) for l in back["loops"]] == [(l["opened_note"], len(l["events"])) for l in L10["loops"]],
       "sheet round trip keeps loops and events")


def test_teammate_fixes() -> None:
    """Fixes from the teammate's review of clients 83 and 102 (data_pipeline/train/teammate_comments/)."""
    from build_train import dedupe_and_cap
    from derive_case import no_contact_notes, trim_gloss
    from render_card import cant_tell_items, pick_seen
    from sweep_opus import apply_changes
    n83 = NOTES[83]
    ok(no_contact_notes(n83, [13, 28, 53, 109], missed=[53]) == [53], "missed-contact notes come from the cache, not the regex")
    span = {"note_idx": 53, "cue": 3, "strength": "clear", "quote": "Case Manager calls client", "shows": "trying again"}
    lab = {"client": 83, "spans": [span], "loops": []}
    ok(len(derive(lab, list(range(42, 54)), n83, missed=[53])["spans"]) == 1, "retry kept when its own note records the miss")
    ok(not derive(lab, list(range(42, 54)), n83, missed=[])["spans"], "retry dropped when no note records a miss")
    ok(trim_gloss("checking on the transportation plan from Note 23", lambda r: r > 30) == "checking on the transportation plan",
       "out-of-window note reference trimmed, gloss kept")
    ok(trim_gloss("checking on Note 23", lambda r: r > 30) is None, "gloss with nothing left falls back")
    # no padding: two clear spans and borderline ones -> borderline only while Seen has fewer than 3 lines
    sp = [dict(note_idx=i, cue=c, strength=st, quote=f"q{i}", shows="x y z") for i, c, st in
          ((1, 1, "clear"), (5, 2, "clear"), (8, 6, "borderline"), (9, 1, "borderline"), (10, 2, "borderline"))]
    sp.append(dict(note_idx=11, cue=4, strength="clear", quote="q11", shows="a readiness change with no plan change written"))
    seen = pick_seen({"note_idxs": list(range(12)), "spans": sp, "loops": []})
    ok(len(seen) == 3 and sum(s["strength"] == "borderline" for s in seen) == 1, "Seen not padded with borderline lines")
    ok(all(s["note_idx"] != 11 for s in seen), "an absence is not used as Seen evidence")
    loops = [dict(loop_id=f"L{k}", item=f"item {w}", type=t, opened_note=o, opened_quote="x", recorded="r", unknown="u", question="",
                  events=[], state="silent-open") for k, (w, t, o) in enumerate((("alpha", "referral", 1), ("bravo", "application", 2),
                                                                                ("charlie", "crisis_response", 6)))]
    cands = cant_tell_items({"note_idxs": list(range(12)), "spans": [], "loops": loops, "no_contact_notes": []})
    ok(cands[0]["loop"] and cands[0]["loop"]["type"] == "crisis_response", "open crisis response is the first Can't tell line")
    rows = [{"client": 1, "note_idxs": [k * 6], "card": f'Seen:\n- Note {k}: "a" may show x\n- Note 9: "b" may show y\n'
             f'- Note 8: "c" may show z\nTo talk about: q{k}?'} for k in range(14)]
    rows[1]["card"] = rows[0]["card"]
    kept, st = dedupe_and_cap(rows)
    ok(st["near_duplicate"] >= 1 and len(kept) <= 10, "near-duplicate neighbour windows dropped and clients capped")
    lab = {"client": 102, "spans": [{"note_idx": 4, "cue": 1, "strength": "borderline", "quote": "No answer.", "shows": "x y z"}], "loops": []}
    unit = {"unit_id": "102c0", "target": [0, 1, 2, 3, 4, 5], "context": [], "later": []}
    raw = {"unit": unit, "labels": {"changes": [
        {"op": "remove", "pattern": "P6", "target": "S1", "reason": "r"},
        {"op": "add_span", "pattern": "P6", "reason": "r", "span": {"note_idx": 4, "cue": 3, "strength": "clear", "quote": "No answer.", "shows": "x y z"}},
        {"op": "add_span", "pattern": "P7", "reason": "r", "span": {"note_idx": 4, "cue": 6, "strength": "clear", "quote": "words not in the note", "shows": "x"}}]}}
    new, log = apply_changes(lab, [raw], NOTES[102], 5, [4])
    ok([(s["cue"], s["quote"]) for s in new["spans"]] == [(3, "No answer.")] and not log[2]["applied"],
       "sweep applies valid changes and rejects a quote not in the note")


def test_dup_loop_merge() -> None:
    from merge_dup_loops import candidates, merge
    n = {0: "Referred to the job program. Sent referral request to hold the slot.", 1: "The slot is still held.", 2: "Gave a bus pass."}
    ev = {"note_idx": 1, "quote": "The slot is still held.", "stage": "status", "link": "explicit", "recorded": "slot held"}
    a = {"loop_id": "L1", "item": "the job program referral", "type": "referral", "opened_note": 0, "opened_quote": "Referred to the job program.",
         "recorded": "a referral", "unknown": "whether he started", "question": "Did he start?", "events": [ev]}
    b = dict(a, loop_id="L2", item="the slot hold request", opened_quote="Sent referral request to hold the slot.", events=[ev])
    c = dict(a, loop_id="L3", item="bus pass", opened_note=2, opened_quote="Gave a bus pass.", events=[])
    pairs = candidates([a, b, c])
    ok(pairs == [(0, 1)], "candidates: loops sharing an event")
    new, log = merge({"spans": [], "loops": [a, b, c]}, pairs, [{"pair": 0, "same_item": True, "stage": "status", "reason": "x"}], n, 2, [])
    ok([lp["loop_id"] for lp in new["loops"]] == ["L1", "L3"] and len(new["loops"][0]["events"]) == 1, "same item merged, event kept once")
    new, _ = merge({"spans": [], "loops": [a, b, c]}, pairs, [{"pair": 0, "same_item": False, "stage": "status", "reason": "x"}], n, 2, [])
    ok(len(new["loops"]) == 3, "different items left alone")


def test_two_crises_both_shown() -> None:
    from render_card import cant_tell_items
    lp = lambda n, item, typ="crisis_response": {"item": item, "type": typ, "opened_note": n, "state": "silent-open", "events": [],
                                                 "recorded": f"a crisis in Note {n}", "unknown": "how the client was afterward"}
    case = {"note_idxs": list(range(132, 144)), "spans": [{"cue": 3}], "no_contact_notes": [],
            "loops": [lp(139, "the in-office crisis response for self-harm risk"), lp(142, "the 911 crisis response in the office"),
                      lp(133, "the housing application", "application"), lp(134, "the housing application again", "application")]}
    items = [c["loop"]["item"] for c in cant_tell_items(case) if c["loop"]]
    ok(items[:2] == ["the in-office crisis response for self-harm risk", "the 911 crisis response in the office"],
       "two crises in different notes both reach Can't tell (client 83 Notes 139 and 142)")
    ok("the housing application again" not in items, "a re-opened non-crisis item is still shown once")


if __name__ == "__main__":
    for t in (test_windows, test_derive, test_render, test_auto_checks, test_merge, test_batch_helpers, test_repairs, test_check_cards_and_wording, test_extended_splits, test_opus_review_build, test_plants_undone, test_sheets_roundtrip, test_teammate_fixes, test_dup_loop_merge, test_two_crises_both_shown):
        t()
    print("all tests passed" if not FAILS else f"{len(FAILS)} FAILED")
    raise SystemExit(1 if FAILS else 0)
