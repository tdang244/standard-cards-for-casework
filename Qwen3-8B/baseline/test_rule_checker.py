#!/usr/bin/env python3
"""Tests for rule_checker.py (no GPU, no torch).

    python test_rule_checker.py           # unit tests: each rule fires on a bad card and stays quiet on a clean one
    python test_rule_checker.py --eval    # line-level precision/recall against the hand-coded pilot failures
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from rule_checker import check_card, feedback_text, hard_violations

HERE = Path(__file__).resolve().parent

NOTES = {
    0: "Case manager called client, no answer. Left voicemail with callback number.",
    1: "Client came in for a check-in after missed phone contact last week. Case Manager helped set up a housing intake request with [ORG] for Tuesday at 10am.",
    2: "Case Manager provided clothing from closet. ONE $10 [ORG] GIFT CARD PROVIDED.",
    3: "Case Manager checked the status of the intake request with [ORG] and it was still pending. Next visit set for Friday at 2pm.",
    4: "Client reported the housing intake request was approved. Case Manager rescheduled the Friday visit to Monday because client has a new job.",
    5: "Case Manager went over bus routes. Client plans to return next week.",
}

CLEAN = """Looked for: setting next steps, following up on earlier work, trying again after no contact, and adapting plans when circumstances change.
Seen:
- Note 1: "after missed phone contact last week" may show trying again after no contact
- Note 3: "checked the status of the intake request with [ORG]" may show following up on the request from Note 1
- Note 4: "rescheduled the Friday visit to Monday" may show adapting the plan when the client got a new job
Can't tell:
- Note 3: records the intake request as pending; no later note says whether the intake took place
- Note 5: records that the client plans to return next week; no appointment date is written
To talk about: What is still open for this client between the approved intake and the next visit?"""


def swap(card: str, old: str, new: str) -> str:
    assert old in card, old
    return card.replace(old, new, 1)


CASES = [
    ("clean card has no hard violations", CLEAN, None),
    ("provision labelled as retry", swap(CLEAN, '- Note 1: "after missed phone contact last week" may show trying again after no contact',
                                         '- Note 2: "Case Manager provided clothing from closet" may show trying again after no contact'), "provision_as_cue"),
    ("quote not verbatim", swap(CLEAN, '"checked the status of the intake request with [ORG]"', '"checked on the intake request with [ORG]"'), "quote_not_verbatim"),
    ("quote too long (20+ words)", swap(CLEAN, '"rescheduled the Friday visit to Monday"',
                                        '"Client reported the housing intake request was approved. Case Manager rescheduled the Friday visit to Monday because client has a new job"'),
     "quote_too_long"),
    ("three Seen lines from one note", swap(CLEAN, "Can't tell:", '- Note 4: "was approved" may show a status\n- Note 4: "has a new job" may show a change\nCan\'t tell:'), "max_per_note"),
    ("Can't tell quotes the note", swap(CLEAN, "- Note 5: records that the client plans to return next week; no appointment date is written",
                                        '- Note 5: "Client plans to return next week"'), "quote_instead_of_gap"),
    ("last note silent about later notes", swap(CLEAN, "- Note 5: records that the client plans to return next week; no appointment date is written",
                                                "- Note 5: later notes do not say whether the client returned"), "forward_reference"),
    ("Can't tell refers to a later note", swap(CLEAN, "- Note 5: records that the client plans to return next week; no appointment date is written",
                                               "- Note 3: doesn't say whether the visit in note 4 happened"), "forward_reference"),
    ("how do we ensure", swap(CLEAN, "What is still open for this client between the approved intake and the next visit?",
                              "How do we ensure the client keeps the Monday visit?"), "bad_question_stem"),
    ("two-part question", swap(CLEAN, "What is still open for this client between the approved intake and the next visit?",
                               "Which items are still open, and what context would help clarify the next steps?"), "question_two_parts"),
    ("yes/no question", swap(CLEAN, "What is still open for this client between the approved intake and the next visit?",
                             "Did the client attend the intake?"), "question_yes_no"),
    ("over the Can't tell cap", swap(CLEAN, "To talk about:", "- Note 0: a\n- Note 1: b\n- Note 2: c\nTo talk about:"), "over_cap_cant_tell"),
    ("sections missing", "Seen:\n- Note 1: \"x\" may show y", "sections_missing"),
]

LONG_NOTES = {i: ("Case Manager set up a follow up appointment and checked the referral." if i >= 3 else "Client came in to talk about housing.") for i in range(8)}


def run_unit_tests() -> int:
    fails = 0
    for name, card, want in CASES:
        codes = {v["code"] for v in check_card(card, NOTES)}
        hard = {v["code"] for v in hard_violations(check_card(card, NOTES))}
        ok = (not hard) if want is None else (want in codes)
        print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  (wanted {want}, got {sorted(codes)})"))
        fails += not ok
    # early-note bias: 8 notes, three Seen lines all from the first half, later notes have follow-up words
    early = ("Looked for: x\nSeen:\n"
             + "\n".join(f'- Note {i}: "Client came in to talk about housing." may show a next step' for i in (0, 1, 2))
             + "\nCan't tell:\n- Note 2: records a talk; no plan is written\nTo talk about: What is still unclear across these notes?")
    codes = {v["code"] for v in check_card(early, LONG_NOTES)}
    ok = "early_note_bias" in codes
    print(("ok   " if ok else "FAIL ") + "early note bias" + ("" if ok else f"  (got {sorted(codes)})"))
    fails += not ok
    # retry label with no missed contact anywhere in the case (LONG_NOTES has none), and with one (NOTES note 0)
    retry_card = ("Looked for: x\nSeen:\n- Note 3: \"Case Manager set up a follow up appointment\" may show trying again after no contact"
                  "\nCan't tell:\n- Note 3: records an appointment; the outcome is not written down\nTo talk about: What is still unclear?")
    ok = "retry_without_no_contact" in {v["code"] for v in check_card(retry_card, LONG_NOTES)}
    print(("ok   " if ok else "FAIL ") + "retry label without any earlier missed contact")
    fails += not ok
    ok = "retry_without_no_contact" not in {v["code"] for v in check_card(
        swap(CLEAN, "- Note 3: records the intake request as pending; no later note says whether the intake took place",
             "- Note 3: records an appointment; the outcome is not written down"), NOTES)}
    print(("ok   " if ok else "FAIL ") + "retry label is fine after a recorded missed contact")
    fails += not ok
    # possibly contradicted: soft only
    contra = swap(CLEAN, "- Note 5: records that the client plans to return next week; no appointment date is written",
                  "- Note 2: doesn't say whether clothing was provided")
    v = check_card(contra, NOTES)
    ok = any(x["code"] == "possibly_contradicted_by_note" and not x["hard"] for x in v)
    print(("ok   " if ok else "FAIL ") + "contradicted Can't tell is flagged (soft)" + ("" if ok else f"  (got {[x['code'] for x in v]})"))
    fails += not ok
    # the retry message names the failed rules and nothing else
    fb = feedback_text(check_card(swap(CLEAN, "What is still open for this client between the approved intake and the next visit?", "Did the client attend?"), NOTES))
    ok = "yes or no" in fb and "Note 1" not in fb
    print(("ok   " if ok else "FAIL ") + "retry message lists only the failed rule" + ("" if ok else f"\n{fb}"))
    fails += not ok
    return fails


def run_retry_tests() -> int:
    """Retry path with a fake model (no GPU): bad card first, clean card second."""
    from run_baseline import generate_with_retry

    case = {"case_id": "t1", "notes": [{"note_idx": i, "text": t} for i, t in NOTES.items()]}
    template = "Notes:\n{notes}\nWrite the card."
    bad = swap(CLEAN, "What is still open for this client between the approved intake and the next visit?", "Did the client attend?")

    def make_gen(outputs: list[str]):
        calls: list[list[dict]] = []

        def gen(messages):
            calls.append(messages)
            return {"raw": "<think>\n\n</think>\n\n" + outputs[min(len(calls), len(outputs)) - 1], "chat": "chat", "n_in": 100,
                    "n_new": 50, "seconds": 0.1, "hit_max": False}
        gen.calls = calls
        return gen

    fails = 0
    checks = []
    g = make_gen([bad, CLEAN])
    row = generate_with_retry(case, template, g, retry=True)
    checks.append(("bad then clean: retried and final is the retry", row["retried"] and row["final_source"] == "retry" and row["card"] == bad and row["final_card"] == CLEAN))
    checks.append(("retry sees card + feedback", len(g.calls) == 2 and g.calls[1][1]["content"] == bad and "yes or no" in g.calls[1][2]["content"]))
    g = make_gen([CLEAN])
    row = generate_with_retry(case, template, g, retry=True)
    checks.append(("clean first: no retry", not row["retried"] and len(g.calls) == 1 and row["final_source"] == "raw"))
    g = make_gen([bad, CLEAN])
    row = generate_with_retry(case, template, g, retry=False)
    checks.append(("--no-retry: one call, raw kept", not row["retried"] and len(g.calls) == 1 and row["final_card"] == bad))
    g = make_gen([bad, bad.replace("Did the client attend?", "Was it approved?")])
    row = generate_with_retry(case, template, g, retry=True)
    checks.append(("retry no better: final stays raw", row["retried"] and row["final_source"] == "raw"))
    for name, ok in checks:
        print(("ok   " if ok else "FAIL ") + name)
        fails += not ok
    return fails


def run_eval() -> None:
    cases = {}
    for line in (HERE / "data" / "pilot_cases.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        cases[c["case_id"]] = {n["note_idx"]: " ".join(n["text"].split()) for n in c["notes"]}
    run = HERE / "results" / "baseline-3523784"
    coding = list(csv.DictReader(open(run / "failure_coding.csv", encoding="utf-8")))
    mapping = [
        ("seen", {"quote:reworded", "quote:fabricated_cue_echo"}, {"quote_not_verbatim"}),
        ("seen", {"cue:mismatch_clear", "cue:mismatch_arguable"}, {"retry_without_no_contact", "provision_as_cue", "template_line_as_cue"}),
        ("cant_tell", {"gap:forward_ref"}, {"forward_reference"}),
        ("cant_tell", {"gap:quotes_note_not_a_gap"}, {"quote_instead_of_gap"}),
        ("cant_tell", {"gap:contradicted_by_own_note"}, {"possibly_contradicted_by_note"}),
    ]
    flagged: dict[tuple, set] = {}
    for line in (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("error"):
            continue
        for v in check_card(r["card"], cases[r["case_id"]]):
            if v["where"].startswith("Note "):
                key = (r["prompt"], r["case_id"], "seen", v["where"].split()[1])
            else:
                key = (r["prompt"], r["case_id"], "cant_tell", v["where"])
            flagged.setdefault(key, set()).add(v["code"])

    def hit(row: dict, codes: set[str]) -> bool:
        for key, got in flagged.items():
            if key[:3] != (row["prompt"], row["client"], row["section"]):
                continue
            if row["section"] == "seen" and key[3] != row["note"]:
                continue
            if row["section"] == "cant_tell" and row["text"].strip('"')[:30] not in key[3]:
                continue
            if got & codes:
                return True
        return False

    print(f"{'hand code':36s}{'checker code':36s}  coded  caught  checker-only")
    for section, hand, ours in mapping:
        rows = [r for r in coding if r["section"] == section]
        coded = [r for r in rows if set(r["codes"].split(";")) & hand]
        caught = sum(hit(r, ours) for r in coded)
        only = sum(1 for r in rows if not (set(r["codes"].split(";")) & hand) and hit(r, ours))
        print(f"{','.join(sorted(hand))[:34]:36s}{','.join(sorted(ours))[:34]:36s}  {len(coded):5d}  {caught:6d}  {only:12d}")
    print("not covered by any rule: gap:self_ref, quote:case_only")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", action="store_true")
    a = ap.parse_args()
    if a.eval:
        run_eval()
    else:
        n = run_unit_tests() + run_retry_tests()
        print("all unit tests passed" if not n else f"{n} FAILED")
        sys.exit(1 if n else 0)
