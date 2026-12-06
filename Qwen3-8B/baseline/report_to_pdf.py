#!/usr/bin/env python3
"""Convert the report.md made by make_report.py into a PDF (macOS, uses headless Google Chrome).

    python report_to_pdf.py results/baseline-3523784/report.md
Writes report.html and report.pdf next to the markdown file. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
body { font-family: -apple-system, Helvetica, Arial, sans-serif; font-size: 10.5pt; line-height: 1.4; margin: 0; color: #111; }
h1 { font-size: 18pt; } h2 { font-size: 14pt; margin-top: 22pt; border-bottom: 1px solid #bbb; padding-bottom: 3pt; }
h3 { font-size: 11.5pt; margin-bottom: 4pt; }
table { border-collapse: collapse; margin: 8pt 0; font-size: 9.5pt; }
th, td { border: 1px solid #bbb; padding: 3pt 7pt; text-align: left; } th { background: #eee; }
pre { background: #f5f5f5; border: 1px solid #ddd; padding: 6pt; font-size: 8.5pt; white-space: pre-wrap; word-break: break-word; }
code { background: #f0f0f0; padding: 0 2pt; }
ul { margin: 4pt 0 8pt 0; padding-left: 16pt; } li { margin: 1pt 0; }
details { margin: 6pt 0; } summary { font-weight: bold; cursor: pointer; }
details p { font-size: 9pt; margin: 3pt 0; }
h3 { break-inside: avoid; break-after: avoid; } pre { break-inside: auto; }
h2 { break-after: avoid; }
"""


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def convert(md: str) -> str:
    out: list[str] = []
    lines = md.splitlines()
    i, in_list = 0, False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            close_list()
            i += 1
            block = []
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            out.append("<pre>" + html.escape("\n".join(block)) + "</pre>")
        elif line.startswith("|"):
            close_list()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            i -= 1
            head, body = rows[0], [r for r in rows[2:]]
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>")
            for r in body:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("</table>")
        elif line.startswith("<details"):
            close_list()
            out.append("<details open>" + re.sub(r"^<details[^>]*>", "", line))  # keep <summary> on the same line
        elif line.startswith("</details>"):
            out.append("</details>")
        elif m := re.match(r"(#{1,3}) (.*)", line):
            close_list()
            out.append(f"<h{len(m.group(1))}>{inline(m.group(2))}</h{len(m.group(1))}>")
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{inline(line[2:])}</li>")
        elif line.strip():
            close_list()
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    close_list()
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("--chrome", default=CHROME)
    args = ap.parse_args()

    body = convert(args.report.read_text(encoding="utf-8"))
    page = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    html_path = args.report.with_suffix(".html")
    pdf_path = args.report.with_suffix(".pdf")
    html_path.write_text(page, encoding="utf-8")
    subprocess.run(
        [args.chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
         f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
        check=True, capture_output=True, timeout=120,
    )
    print("wrote", pdf_path)


if __name__ == "__main__":
    main()
