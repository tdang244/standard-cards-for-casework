#!/usr/bin/env python3
"""Turn the filled dev/test sheets into gold labels: <split>/gold/<case_id>.json (same schema as training labels).

    python sheets_to_gold.py --split dev --from-review   # dev with no human check: gold = Opus-reviewed labels
    python sheets_to_gold.py --split dev
    python sheets_to_gold.py --split test        # then: python make_manifest.py --note "test gold added"
    python sheets_to_gold.py --split test --from-review --claude-key   # test key = Claude's labels, as for dev; the
                                                 # human sample check (sheets) then measures its error rate

Single-annotated cases take their annotator's sheet. Double-annotated cases take the third person's ADJ sheet
(made by agreement.py --write-adjudication); without it they take A1 and are marked `adjudicated: false`.
Each annotator's own labels are kept in <split>/gold/by_annotator/ for agreement and the anchoring check.
Run check_sheets.py on every sheet first.
"""

from __future__ import annotations

import argparse
import json

from common import DATA_PIPELINE
from sheets import read_csv, rows_to_labels


def undo_plants(lab: dict, plants: list[dict]) -> int:
    """Put back any planted error a person left in place (the plant key says what was changed). Returns how many."""
    n = 0
    for pl in plants:
        if pl["kind"] == "span":
            old, new = (int(x) for x in pl["change"].replace("cue ", "").split(" -> "))
            for sp in lab["spans"]:
                if sp["note_idx"] == pl["note_idx"] and sp["quote"] == pl["quote"] and sp["cue"] == new:
                    if not any(t["note_idx"] == sp["note_idx"] and t["quote"] == sp["quote"] and t["cue"] == old for t in lab["spans"]):
                        sp["cue"] = old
                        n += 1
        else:
            for lp in lab["loops"]:
                if lp["item"] != pl["loop"]:
                    continue
                for e in lp["events"]:
                    if e["note_idx"] != pl["note_idx"]:
                        continue
                    if pl["change"] == "link unclear -> explicit" and e["link"] == "explicit":
                        e["link"] = "unclear"
                        n += 1
                    elif pl["change"].endswith("-> outcome") and e["stage"] == "outcome":
                        e["stage"] = pl["change"].split()[1]
                        n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--from-review", action="store_true", help="skip the sheets: gold = <split>/resolved (or reviewed) labels")
    ap.add_argument("--claude-key", action="store_true", help="needed with --split test --from-review: the test key is Claude-made, "
                    "audited afterwards on the fixed sheet sample (decided 2026-11-22, after the test cards were generated)")
    a = ap.parse_args()
    sheets, gold = DATA_PIPELINE / a.split / "sheets", DATA_PIPELINE / a.split / "gold"
    if a.from_review:
        if a.split == "test" and not a.claude_key:
            raise SystemExit("test gold from the model review needs --claude-key (the test key is then Claude-made; "
                             "the checked sheet sample measures its error rate)")
        gold.mkdir(parents=True, exist_ok=True)
        src = "resolved" if (DATA_PIPELINE / a.split / "resolved").exists() else "reviewed"
        revs = sorted((DATA_PIPELINE / a.split / src).glob("*.json"))
        for p in revs:
            r = json.loads(p.read_text())
            (gold / p.name).write_text(json.dumps({"unit_id": r["case_id"], "split": a.split, "source": "opus_tiebreak" if src == "resolved" else "opus_review",
                                                   "adjudicated": False, "human_checked": False, "prefilled_from_draft": True,
                                                   **{k: v for k, v in r["label"].items() if k != "unit_id"}}, indent=1, ensure_ascii=False))
        print(f"wrote {len(revs)} {a.split} gold files from the Opus-reviewed labels (no human check)")
        return
    assign = json.loads((sheets / "assignment.json").read_text())
    by_ann = {}
    for ann in assign["annotators"] + ["ADJ"]:
        n, l = sheets / f"{a.split}_notes_{ann}.csv", sheets / f"{a.split}_loops_{ann}.csv"
        if n.exists():
            by_ann[ann] = rows_to_labels(read_csv(n), read_csv(l) if l.exists() else [])
    (gold / "by_annotator").mkdir(parents=True, exist_ok=True)
    for ann, labs in by_ann.items():
        for cid, lab in labs.items():
            (gold / "by_annotator" / f"{cid}__{ann}.json").write_text(json.dumps({"unit_id": cid, **lab}, indent=1, ensure_ascii=False))
    not_adj = []
    key_path = DATA_PIPELINE / a.split / "keys" / "planted.json"
    plants = json.loads(key_path.read_text()) if key_path.exists() else {}
    undone = 0
    for cid, owners in assign["cases"].items():
        if cid in assign["double_cases"] and cid in by_ann.get("ADJ", {}):
            lab, src, adj = by_ann["ADJ"][cid], "ADJ", True
        else:
            src = owners[0]
            lab, adj = by_ann[src][cid], len(owners) == 1
            if not adj:
                not_adj.append(cid)
        if src != assign.get("blank_for", {}).get(cid):  # a pre-filled sheet: no planted error may reach the gold
            lab = json.loads(json.dumps(lab))
            undone += undo_plants(lab, plants.get(cid, []))
        (gold / f"{cid}.json").write_text(json.dumps({"unit_id": cid, "split": a.split, "source": src, "adjudicated": adj,
                                                      "prefilled_from_draft": assign["prefilled"] and src != assign.get("blank_for", {}).get(cid),
                                                      **lab}, indent=1, ensure_ascii=False))
    print(f"wrote {len(assign['cases'])} gold files to {a.split}/gold/; {undone} planted errors nobody fixed were put back"
          + (f"; not adjudicated yet: {not_adj}" if not_adj else ""))


if __name__ == "__main__":
    main()
