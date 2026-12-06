#!/usr/bin/env python3
"""Word document: for every test case, the notes, the answer key's card and the LoRA v2 + DPO card side by side,
with the case's scores.

    cd data_pipeline/pipeline && <python with python-docx> ../../writeup/make_test_docx.py [out.docx]

Reads data_pipeline/test/test_cases.jsonl, data_pipeline/test/gold/ (via the scorer), data_pipeline/test/test.jsonl (answer-key cards) and the DPO
test predictions (lora_dpo/results_test/eval-3600230/tuned). Scores use score_vs_gold.py (current matching) and
rule_checker.py, the same as the write-up tables.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

PIPE = Path(__file__).resolve().parents[1] / "data_pipeline" / "pipeline"
sys.path.insert(0, str(PIPE / "scoring"))
sys.path.insert(0, str(PIPE.parents[1] / "Qwen3-8B" / "baseline"))
from score_vs_gold import DATA_PIPELINE, derive, load_missed, load_notes, parse_card, read_jsonl, score_case  # noqa: E402
from rule_checker import check_card  # noqa: E402

ROOT = PIPE.parents[1]
MODELS = ROOT / "Qwen3-8B"
DPO = MODELS / "lora_dpo" / "results_test" / "eval-3600230" / "tuned" / "predictions.jsonl"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "writeup" / "test_dpo_vs_key.docx"
TEAL, GRAY, RED = RGBColor(0x0F, 0x4C, 0x5C), RGBColor(0x5B, 0x6B, 0x75), RGBColor(0xB4, 0x23, 0x18)
SECTIONS = ("Looked for:", "Seen:", "Can't tell:", "To talk about:")


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def card_into(cell, card: str):
    cell.paragraphs[0].text = ""
    first = True
    for raw in card.strip().split("\n"):
        line = raw.rstrip()
        if not line.strip():
            continue
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(2)
        head = next((s for s in SECTIONS if line.startswith(s)), None)
        if head:
            r = p.add_run(head)
            r.bold = True
            r.font.color.rgb = TEAL
            rest = line[len(head):].strip()
            if rest:
                p.add_run(" " + rest)
        else:
            p.add_run(line)
            p.paragraph_format.left_indent = Inches(0.12)
        for r in p.runs:
            r.font.size = Pt(9)


def main() -> None:
    notes_all = load_notes()
    cases = read_jsonl(DATA_PIPELINE / "test" / "test_cases.jsonl")
    key = {r["case_id"]: r["card"] for r in read_jsonl(DATA_PIPELINE / "test" / "test.jsonl")}
    dpo = {str(r["case_id"]): r for r in read_jsonl(DPO)}

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(0.8)
        s.top_margin = s.bottom_margin = Inches(0.7)

    doc.add_heading("Test set: notes, answer key and LoRA v2 + DPO cards", 0)
    doc.add_paragraph(
        "40 test cases, each up to 12 consecutive notes from one client (24 clients). Each case starts on a new page "
        "with its scores, then the answer key's card next to the card written by the final model (LoRA v2 + DPO, "
        "generated once, greedy), then the notes themselves. The answer key is the Claude labels (Sonnet draft, Opus review and tie-break) "
        "written as a full-style card; it is being sample-checked by people.")
    doc.add_paragraph(
        "How to read the scores: rule mistakes need no answer key. 'Seen backed' = quotes that match a labelled "
        "evidence span in that note. 'Can't tell real' = Can't tell lines that match an item the labels leave open. "
        "'Key items raised' and 'crises raised' count the key card's Can't tell items (and crisis items) that the "
        "DPO card also raises; the DPO card may raise other valid open items the key card does not show.")
    p = doc.add_paragraph()
    r = p.add_run("Do not share with the people checking the test key until their check is finished.")
    r.bold = True
    r.font.color.rgb = RED

    tot = dict(rules=0, rule_cards=0, seen=0, seen_n=0, cant=0, cant_n=0, key=0, key_n=0, cr=0, cr_n=0)
    rows = []
    for c in cases:
        cid = c["case_id"]
        notes = notes_all[c["client"]]
        idxs = [n["note_idx"] for n in c["notes"]]
        mc = load_missed("test", c["client"])
        lab = json.loads((DATA_PIPELINE / "test" / "gold" / f"{cid}.json").read_text())
        dcase = derive(lab, idxs, notes, cid, sorted(mc) if mc is not None else None)
        nmap = {i: " ".join(notes[i].split()) for i in idxs}
        card = dpo[cid].get("final_card") or dpo[cid]["card"]
        s = score_case(card, dcase, nmap, parse_card(key[cid], nmap))
        viol = [v for v in check_card(card, nmap) if v["hard"]]
        rows.append((c, idxs, card, s, viol))
        tot["rules"] += len(viol)
        tot["rule_cards"] += bool(viol)
        for a, b, k in (("seen", "seen_n", ("seen_supported", "n_seen_parsed")), ("cant", "cant_n", ("cant_grounded", "cant_item_lines")),
                        ("key", "key_n", ("gold_cant_hit", "gold_cant_n")), ("cr", "cr_n", ("crisis_hit", "crisis_n"))):
            tot[a] += s.get(k[0], 0)
            tot[b] += s.get(k[1], 0)

    doc.add_heading("Summary over the 40 cases", 1)
    t = doc.add_table(rows=0, cols=2)
    t.style = "Light Grid Accent 1"
    pc = lambda a, b: f"{100 * a / b:.0f}% ({a}/{b})" if b else "n/a"
    for k, v in (("Rule mistakes per card", f"{tot['rules'] / len(rows):.2f}"),
                 ("Cards with any rule mistake", pc(tot["rule_cards"], len(rows))),
                 ("Seen quotes backed by a label", pc(tot["seen"], tot["seen_n"])),
                 ("Can't tell lines that are real open items", pc(tot["cant"], tot["cant_n"])),
                 ("Key's Can't tell items also raised", pc(tot["key"], tot["key_n"])),
                 ("Key's crisis items also raised", pc(tot["cr"], tot["cr_n"]))):
        cells = t.add_row().cells
        cells[0].text, cells[1].text = k, v

    for c, idxs, card, s, viol in rows:
        doc.add_page_break()
        doc.add_heading(f"Case {c['case_id']}  (client {c['client']}, notes {idxs[0]}–{idxs[-1]}, {len(idxs)} notes)", 1)
        sc = doc.add_paragraph()
        sc.paragraph_format.space_after = Pt(6)
        items = [("Rule mistakes", str(len(viol)) + (f" ({', '.join(sorted({v['code'] for v in viol}))})" if viol else "")),
                 ("Seen backed", f"{s['seen_supported']}/{s['n_seen_parsed']}"),
                 ("Can't tell real", f"{s['cant_grounded']}/{s['cant_item_lines']}"),
                 ("Key items raised", f"{s.get('gold_cant_hit', 0)}/{s.get('gold_cant_n', 0)}"),
                 ("Crises raised", f"{s.get('crisis_hit', 0)}/{s.get('crisis_n', 0)}"),
                 ("Question on an open item", "yes" if s["question_open"] else "no")]
        for i, (k, v) in enumerate(items):
            r = sc.add_run(f"{k}: ")
            r.bold = True
            r.font.size = Pt(9.5)
            r2 = sc.add_run(v + ("   |   " if i < len(items) - 1 else ""))
            r2.font.size = Pt(9.5)
            if k == "Rule mistakes" and viol:
                r2.font.color.rgb = RED

        doc.add_heading("Cards", 2)
        tb = doc.add_table(rows=2, cols=2)
        tb.style = "Table Grid"
        tb.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, h in enumerate(("Answer key", "LoRA v2 + DPO")):
            cell = tb.rows[0].cells[j]
            cell.text = h
            cell.paragraphs[0].runs[0].bold = True
            shade(cell, "DCE9EC")
        card_into(tb.rows[1].cells[0], key[c["case_id"]])
        card_into(tb.rows[1].cells[1], card)
        for row in tb.rows:
            for cell in row.cells:
                cell.width = Inches(3.45)

        doc.add_heading("Notes", 2)
        for n in c["notes"]:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(f"Note {n['note_idx']}: ")
            r.bold = True
            r.font.size = Pt(9.5)
            r2 = p.add_run(" ".join(n["text"].split()))
            r2.font.size = Pt(9.5)
            if n["note_idx"] == idxs[-1]:
                r3 = p.add_run("  (last note: items opened here are not put on the card)")
                r3.italic = True
                r3.font.size = Pt(8.5)
                r3.font.color.rgb = GRAY

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"wrote {OUT}: {len(rows)} cases; DPO rule mistakes {tot['rules']} "
          f"({tot['rules'] / len(rows):.2f} per card), key items raised {tot['key']}/{tot['key_n']}, crises {tot['cr']}/{tot['cr_n']}")


if __name__ == "__main__":
    main()
