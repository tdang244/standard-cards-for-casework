#!/usr/bin/env python3
"""Grow dev to 20 cases and test to 40 (the user's request, 2026-11-14). Run once; it refuses to run twice.

    python extend_splits.py            # writes splits.json, test/test_cases.jsonl, dev/dev_cases.jsonl, train_clients.txt
    python extend_splits.py --dry-run  # print the plan only

Where the new cases come from:
  - the 4 long training clients that were never drafted (61, 62, 82, 86) move out of train: two to test, two to
    dev (seeded draw). No drafted training work is lost;
  - more 12-note windows from the long clients already in dev/test (test 63, 68, 73, 77; dev 64, 76).
All windows are 12 consecutive notes and never overlap another window of the same client, so no note is in two
cases. Windows are spread over the history (each new one as far as possible from the windows already taken).
The existing 36 cases are not touched: new cases are appended after them, so make_sheets.py gives the old cases
the same rows and the same planted errors as before.

Annotators for the new cases are saved in splits.json under "extension" (make_sheets.py reads them): in test about
a third are double-annotated (A1 pre-filled, A2 blank, as before); the others alternate A1/A2.
"""

from __future__ import annotations

import argparse
import datetime
import json
import random
import re

from common import DEV, SPLITS, TEST, TRAIN, load_notes, read_jsonl, write_jsonl

NEW_CLIENTS = [61, 62, 82, 86]
TARGET = {"test": 40, "dev": 20}
MORE_FROM = {"test": [63, 68, 73, 77], "dev": [64, 76]}
PER_OLD_CLIENT = 2  # extra windows per long client already in the split (fewer if the history has no room)
SIZE = 12
DOUBLE_SHARE = 1 / 3

# same missed-contact rule as v1/test_set/select_splits.py, so the "missed_contact" field means the same thing
_TEMPLATE = re.compile(r"\*{3}\s*IF CLIENT RETURNS.*?\*{3}", re.I | re.S)
_MISS = re.compile(
    r"no answer|did not answer|didn'?t answer|\bLVM\b|voicemail|left (a )?(voice)?message|unable to reach|no contact"
    r"|missed (call|appointment|visit|intake)", re.I)


def has_missed_contact(texts: list[str]) -> bool:
    return any(_MISS.search(_TEMPLATE.sub("", t)) for t in texts)


def pick_windows(n_notes: int, taken: list[tuple[int, int]], k: int) -> list[tuple[int, int]]:
    """Up to k new (first, last) windows of SIZE notes that overlap nothing in `taken`, spread over the history."""
    taken, out = list(taken), []
    if not taken and k > 0:  # a fresh client: evenly spaced
        starts = [round(i * (n_notes - SIZE) / max(1, k - 1)) for i in range(k)] if k > 1 else [(n_notes - SIZE) // 2]
        return [(s, s + SIZE - 1) for s in starts]
    for _ in range(k):
        free = [s for s in range(0, n_notes - SIZE + 1) if all(s + SIZE - 1 < a or s > b for a, b in taken)]
        if not free:
            break
        s = max(free, key=lambda s: (min(abs(s - a) for a, _ in taken), -s))
        taken.append((s, s + SIZE - 1))
        out.append((s, s + SIZE - 1))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--seed", default="v2-extend-2026-11-14")
    a = ap.parse_args()
    splits = json.loads(SPLITS.read_text())
    if "extension" in splits:
        raise SystemExit("splits.json is already extended; nothing to do")
    notes = load_notes()
    rng = random.Random(a.seed)
    assert set(NEW_CLIENTS) <= set(splits["train_clients"])
    assert not (TRAIN / "drafts" / "A").exists() or not any(
        p.name.split("c")[0] in {str(c) for c in NEW_CLIENTS} for p in (TRAIN / "drafts" / "A").glob("*.json")), \
        "one of the clients to move already has training drafts"
    movers = NEW_CLIENTS[:]
    rng.shuffle(movers)
    to_split = {"test": sorted(movers[:2]), "dev": sorted(movers[2:])}

    paths = {"test": TEST / "test_cases.jsonl", "dev": DEV / "dev_cases.jsonl"}
    new_cases, new_entries, owners, double = {}, [], {}, []
    for split in ("test", "dev"):
        cases = read_jsonl(paths[split])
        need = TARGET[split] - len(cases)
        added = []
        for c in MORE_FROM[split]:
            taken = [tuple(x["window"]) for x in cases if x["client"] == c]
            for w in pick_windows(len(notes[c]), taken, PER_OLD_CLIENT):
                added.append((c, w))
        left = need - len(added)
        assert left >= len(to_split[split]), (split, need, len(added))
        per = [left // len(to_split[split]) + (i < left % len(to_split[split])) for i in range(len(to_split[split]))]
        for c, k in zip(to_split[split], per):
            added += [(c, w) for w in pick_windows(len(notes[c]), [], k)]
        rows = []
        for c, (lo, hi) in added:
            used = {x["case_id"] for x in cases + rows if x["client"] == c}
            k = next(i for i in range(1, 100) if f"{c}w{i}" not in used)
            idxs = sorted(notes[c])[lo:hi + 1]
            row = {"case_id": f"{c}w{k}", "client": c, "split": split, "window": [idxs[0], idxs[-1]],
                   "notes": [{"note_idx": i, "text": notes[c][i]} for i in idxs]}
            rows.append(row)
            new_entries.append({"case_id": row["case_id"], "client": c, "split": split, "window": row["window"],
                                "n_notes": len(idxs), "missed_contact": has_missed_contact([notes[c][i] for i in idxs])})
        new_cases[split] = rows
        ids = [r["case_id"] for r in rows]
        dbl = sorted(rng.sample(ids, round(DOUBLE_SHARE * len(ids)))) if split == "test" else []
        double += dbl
        load = {"A1": 0, "A2": 0}
        for ann in json.loads((paths[split].parent / "sheets" / "assignment.json").read_text())["cases"].values():
            for x in ann:
                load[x] += 1
        for cid in ids:
            if cid in dbl:
                owners[cid] = ["A1", "A2"]
            else:
                ann = min(load, key=lambda x: (load[x], x))
                owners[cid] = [ann]
                load[ann] += 1
        print(f"{split}: {len(cases)} -> {len(cases) + len(rows)} cases; new clients {to_split[split]}; added",
              ", ".join(f"{r['case_id']} (notes {r['window'][0]}-{r['window'][1]})" for r in rows))
        print(f"  double-annotated new cases: {dbl or 'none'}; A1/A2 load after: {load}")
    if a.dry_run:
        return

    for split in ("test", "dev"):
        write_jsonl(paths[split], read_jsonl(paths[split]) + new_cases[split])
    splits["train_clients"] = [c for c in splits["train_clients"] if c not in NEW_CLIENTS]
    splits["test_clients"] = sorted(splits["test_clients"] + to_split["test"])
    splits["dev_clients"] = sorted(splits["dev_clients"] + to_split["dev"])
    splits["cases"] += new_entries
    splits["extension"] = {
        "date": datetime.date.today().isoformat(),
        "why": "more dev/test data: dev 10 -> 20 cases, test 26 -> 40",
        "moved_from_train": to_split, "added_cases": [e["case_id"] for e in new_entries],
        "owners": owners, "double_cases": sorted(double), "seed": a.seed}
    SPLITS.write_text(json.dumps(splits, indent=1) + "\n")
    (TRAIN / "train_clients.txt").write_text("\n".join(map(str, splits["train_clients"])) + "\n")
    print("wrote splits.json, test_cases.jsonl, dev_cases.jsonl, train/train_clients.txt")


if __name__ == "__main__":
    main()
