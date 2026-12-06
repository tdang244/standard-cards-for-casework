#!/usr/bin/env python3
"""Build the example cards for the v2 and v3 prompts from the real notes, verify them, and (after approval) apply them.

    python make_examples.py            # build + verify; writes prompts/drafts/example_*.txt (no prompt file is touched)
    python make_examples.py --apply    # replace the examples inside v2_adjusted.txt and v3_three_examples.txt in place

Examples: A = client 10, B = client 112, C = client 105. v2 gets A and B; v3 gets A, B and C.
Every card must pass rule_checker with zero hard violations (exact quotes, caps, cue fit, coverage, question style).
Cards are written by hand below, from the notes only. None of these clients is in the v2 test, dev or training sets.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from rule_checker import check_card

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent  # repository root
LOOKED_FOR = ("Looked for: setting next steps, following up on earlier work, trying again after no contact, "
              "adapting plans when circumstances change, planning with the client, and saying who does what")

CARDS = {
    "A": (10, """Seen:
- Note 3: "set up a pickup request for basic items" may show setting a next step for clothing
- Note 4: "confirm the clothing closet pickup request was in queue" may show following up on the request set up in Note 3
- Note 8: "set up a checklist in the text thread" may show setting next steps for the missing application documents
- Note 10: "went over shelter options and updated [ORG] notes" may show the support changing after the client reported a new housing crisis
- Note 11: "set up a housing intake call with [ORG] for Wednesday at 130pm" may show setting a next appointment
Can't tell:
- Note 4: records the laundry voucher as still pending; no later note says whether it was approved or received
- Note 6: records clothing provided from the closet; it does not say whether this was the pickup request set up in Notes 3 and 4
- Note 8: records missing documents for the rental assistance application; no later note says whether the application was completed
- Tries again after no contact: no missed contact is written in these notes, so the clothing and vouchers provided in Notes 3, 4 and 6 are not a retry
To talk about: As housing needs change across these notes, which earlier applications or referrals are still active?"""),
    "B": (112, """Seen:
- Note 1: "helps set up a Coordinated Assessment intake request with [ORG]" may show setting a next step on housing
- Note 5: "a showing was set up with [NAME] at [ORG] for Wednesday at 130pm" may show setting a next appointment
- Note 6: "went to [NAME]'s home to finish his Texas ID paperwork" may show following up on the ID request started in Note 5
- Note 9: "came in for a check-in after missed phone contact last week" may show picking up again after the no-answer call in Note 8
- Note 9: "Next appointment set for Thursday at 130pm" may show setting a next appointment
Can't tell:
- Note 4: records an intake request for [ORG] listings; no note says whether it is the Coordinated Assessment request from Note 1, or what came of either
- Note 5: records a housing showing for Wednesday at 130pm; no later note says whether it took place
- Note 6: records the birth certificate order and ID paperwork; no later note says whether the Texas ID was received
- Note 7: records that the client agreed to a mobile crisis visit; no later note says whether it happened
To talk about: Across these notes, which of the housing and ID steps have no later update?"""),
    "C": (105, """Seen:
- Note 0: "called [ORG] workforce line with [NAME] present, confirmed next job readiness orientation date" may show setting a next step on work
- Note 5: "confirmed the state ID replacement form is still incomplete" may show following up on the ID request
- Note 5: "set an office appointment for Thursday at 1030am to revisit housing steps and paperwork" may show setting a next appointment
- Note 8: "called twice to go over state ID paperwork and bus pass request, no contact made" may show trying again after the missed phone meeting
- Note 9: "client still has no current photo ID" may show following up on the ID request
Can't tell:
- Note 4: records an employment referral entered and showing active; no later note says what came of it
- Note 6: records a next appointment for Thursday at 1030am, the same day and time as the one set in Note 5; no later note says whether it took place
- Note 9: records a $25 gift card arranged for pickup to cover the ID fee; it does not say whether it was picked up or the fee paid
- Note 9: records a call with a collateral contact; since the missed meeting in Note 8, no note shows the client being reached
To talk about: Where does the state ID replacement stand across these notes?"""),
}


def load_notes() -> dict[int, dict[int, str]]:
    csv.field_size_limit(sys.maxsize)
    want = {c for c, _ in CARDS.values()}
    out: dict[int, dict[int, str]] = {c: {} for c in want}
    with open(ROOT / "synthetic_notes.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            c = int(r["folder_id"])
            if c in want:
                out[c][int(r["note_idx"])] = " ".join(r["text"].split())
    return out


def block(n: int, letter: str, notes: dict[int, dict[int, str]]) -> str:
    client, card = CARDS[letter]
    nb = "\n".join(f"[{i}] {t}" for i, t in sorted(notes[client].items()))
    return f"Example {n}\nNotes:\n{nb}\n\nCard:\n{LOOKED_FOR}\n{card}\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    notes = load_notes()
    held_out = json.loads((ROOT / "data_pipeline" / "splits.json").read_text())
    blocked = set(held_out["test_clients"]) | set(held_out["dev_clients"]) | set(held_out["train_clients"])
    bad = False
    for letter, (client, card) in CARDS.items():
        if client in blocked:
            print(f"example {letter}: client {client} is in a held-out or silver group")
            bad = True
        violations = check_card(LOOKED_FOR + "\n" + card, notes[client])
        hard = [v for v in violations if v["hard"]]
        words = max((len(m.split()) for m in re.findall(r'"([^"]+)"', card)), default=0)
        print(f"example {letter} (client {client}, {len(notes[client])} notes): hard violations {len(hard)}, soft {len(violations) - len(hard)}, longest quote {words} words")
        for v in violations:
            print(f"   {'HARD' if v['hard'] else 'soft'} {v['code']}: {v['message']}")
        bad |= bool(hard)
    if bad:
        raise SystemExit("fix the examples before using them")

    drafts = HERE / "prompts" / "drafts"
    drafts.mkdir(exist_ok=True)
    for i, letter in enumerate("ABC", start=1):
        (drafts / f"example_{letter}_client{CARDS[letter][0]}.txt").write_text(block(i, letter, notes), encoding="utf-8")
    print("wrote drafts to", drafts)

    if not args.apply:
        return
    plan = {"v2_adjusted": "AB", "v3_three_examples": "ABC"}
    for name, letters in plan.items():
        path = HERE / "prompts" / f"{name}.txt"
        s = path.read_text(encoding="utf-8")
        start, end = s.index("Example 1\n"), s.index("Now do the same for these notes.")
        s = s[:start] + "\n".join(block(i, L, notes) for i, L in enumerate(letters, start=1)) + s[end:]
        path.write_text(s, encoding="utf-8")
        print("updated", path.name)
    (HERE / "prompts" / "in_prompt_clients.json").write_text(
        json.dumps({name: [CARDS[L][0] for L in letters] for name, letters in plan.items()}, indent=1) + "\n", encoding="utf-8")
    print("wrote in_prompt_clients.json")


if __name__ == "__main__":
    main()
