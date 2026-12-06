#!/usr/bin/env python3
"""Find the notes that record a missed contact by the worker (for Cue 3 and the "Tries again" line).

    python missed_contact.py --split train --clients 83 102     # pilot
    python missed_contact.py --split train                      # batch-1 clients (resumable)
    python missed_contact.py --split dev                        # every client with a dev case
    python missed_contact.py --split test

The NO_CONTACT regex in baseline/rule_checker.py was wrong both ways on the teammate's review of client 83
("checks his phone for missed calls" counted; "calls client after missed check-in" did not). One Opus call per
client reads all of that client's notes in the split and lists the notes where the worker (or the agency) tried to
reach the client and did not. Each quote is checked against its note. Output: <split>/missed_contact/<client>.json
{"client", "notes": {note_idx: quote}, "model", ...}. derive_case.no_contact_notes uses it when it exists.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from common import DATA_PIPELINE, load_notes, notes_block, quote_in, read_jsonl
from draft_labels import call_claude, read_clients_file

MODEL, EFFORT = "claude-opus-5-5", "medium"
SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["missed"],
    "properties": {"missed": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["note_idx", "quote"],
        "properties": {"note_idx": {"type": "integer"}, "quote": {"type": "string"}}}}}})

PROMPT = """You are reading homeless-services case notes for one client. List every note that records a MISSED CONTACT: the case worker (or the worker's agency) tried to reach the client, or expected the client at a set contact, and the contact did not happen.

Counts as a missed contact:
- a call, text or email to the client with no answer or no reply ("no answer", "left VM", "unable to reach client", "have not been able to reach client");
- a first attempt that failed, even if a second attempt in the same note then reached the client ("first call went to VM", "called client, left message, then reached him", "LVM after call dropped"): list the note, since the second attempt is the retry;
- a voicemail or message asking the client to call back, even when the client had emailed or texted earlier ("LVM requesting call back at [PHONE]");
- the client did not come to a set appointment, check-in or visit, or did not come back as planned ("no-show", "after missed check-in", "client did not come back to the office").

Does NOT count:
- the client missed a call from someone else, or worries he missed one ("checks his phone for missed calls from the Benefits Clinic", "worried he missed a clinic call");
- another organisation could not reach the client and the worker only hears about it ("Client reports no contact yet from the housing org");
- the client missed an appointment with ANOTHER provider (a clinic, doctor, court, another agency): "missed last appt due to no reminder call" about a clinic visit, "missed an intake due to no ride". Count a missed appointment only when it was with the worker or the worker's agency; if the note does not say whose appointment it was, use the earlier notes to decide, and leave it out if they do not settle it;
- the worker's call connected and the client talked, even briefly or with a bad outcome, and then hung up, refused or ended the call: "Client was resistant and ended the call ... left a voicemail with contact hours" is a contact, not a missed one, and the voicemail after it is a follow-up message;
- the worker could not reach another organisation or a landlord;
- the template line "***IF CLIENT RETURNS, RESCHEDULE WITH [NAME].***";
- a note that only mentions an earlier missed contact already recorded in an earlier note (list the earlier note), unless this note records a new one.

For each note that counts, give `note_idx` and `quote`: the shortest exact words from that note (copied character for character, under 20 words) that show the missed contact. Notes that do not count are left out. If none count, return an empty list.

=== CASE NOTES (client {client}) ===
{notes}
"""


def note_sets(split: str, clients: list[int] | None) -> dict[int, list[int]]:
    """{client: note numbers to read} for the split."""
    notes = load_notes()
    if split == "train":
        cl = clients or read_clients_file(DATA_PIPELINE / "train" / "batch1_clients.txt")
        return {c: sorted(notes[c]) for c in cl}
    out: dict[int, set] = {}
    for case in read_jsonl(DATA_PIPELINE / split / f"{split}_cases.jsonl"):
        if not clients or case["client"] in clients:
            out.setdefault(case["client"], set()).update(n["note_idx"] for n in case["notes"])
    return {c: sorted(v) for c, v in out.items()}


def load(split: str, client: int) -> dict[int, str] | None:
    """{note_idx: quote} if this client has been checked, else None."""
    p = DATA_PIPELINE / split / "missed_contact" / f"{client}.json"
    if not p.exists():
        return None
    return {int(k): v for k, v in json.loads(p.read_text())["notes"].items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--clients", nargs="+", type=int, default=None)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    notes = load_notes()
    out_dir = DATA_PIPELINE / a.split / "missed_contact"
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = {c: idxs for c, idxs in note_sets(a.split, a.clients).items() if not (out_dir / f"{c}.json").exists()}
    print(f"{a.split} ({MODEL}, effort {EFFORT}): {len(todo)} clients", flush=True)

    def work(item) -> str:
        c, idxs = item
        prompt = PROMPT.replace("{client}", str(c)).replace("{notes}", notes_block(notes[c], idxs))
        r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            r = call_claude(prompt, MODEL, SCHEMA, EFFORT)
        if "error" in r:
            return f"{c}: ERROR {r['error'][:200]}"
        kept, bad = {}, []
        for m in r["labels"]["missed"]:
            n = m["note_idx"]
            if n in idxs and quote_in(m["quote"], notes[c][n]):
                kept[str(n)] = m["quote"]
            else:
                bad.append(m)
        (out_dir / f"{c}.json").write_text(json.dumps(
            {"client": c, "notes": dict(sorted(kept.items(), key=lambda kv: int(kv[0]))), "rejected": bad,
             "n_notes": len(idxs), "model": MODEL, "effort": EFFORT, "prompt_version": 2, "cost_usd": r.get("cost_usd")},
            indent=1, ensure_ascii=False))
        return f"{c}: {len(kept)} of {len(idxs)} notes, {len(bad)} rejected, {r['seconds']}s, ${r.get('cost_usd') or 0:.2f}"

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(work, todo.items()):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
