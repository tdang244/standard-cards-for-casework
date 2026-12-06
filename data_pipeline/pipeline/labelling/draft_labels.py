#!/usr/bin/env python3
"""Draft Standard 6 labels with the Claude CLI (`claude -p`), one call per unit, saved raw and resumable.

    python draft_labels.py --split train --clients-file ../train/batch1_clients.txt --workers 3
    python draft_labels.py --split train --clients 52 --limit 1          # one unit (timing probe)
    python draft_labels.py --split dev                                   # dev cases (test the same way)
    python draft_labels.py --split train --dry-run --clients 52          # print one rendered prompt, no call

One pass: Sonnet 5.5 (full model id, since this CLI's 'sonnet' alias resolves to an older model) at medium effort;
override with --model and --effort. Units:
  - train: each client is cut into chunks of 15 TARGET notes, shown with up to 6 CONTEXT notes before and 11 LATER
    notes after (a training window is 12 notes, so an event more than 11 notes after its opening is never used);
  - dev / test: one unit per case, every note is TARGET.
Output: data_pipeline/<split>/drafts/A/<unit_id>.json with the structured output, the model that answered, cost and duration.
--chunk changes how many TARGET notes go in one call (a fallback if calls are slow); labels stay per client.
The CLI runs with no tools, no settings, no MCP servers and no saved session.
"""

from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402,F401  (puts the other script folders on sys.path)

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import PIPELINE, SPLITS, DATA_PIPELINE, load_notes, notes_block, read_jsonl

MODEL, EFFORT = "claude-sonnet-5-5", "medium"  # the model that answered is saved as resolved_models
DRAFTS = "A"  # folder name under <split>/drafts/
CHUNK, CONTEXT, LATER = 15, 6, 11
# the native install updates itself; the old npm copy in /usr/local/bin is stuck at 2.1.158 (no Opus 5.5)
CLAUDE = str(Path.home() / ".local" / "bin" / "claude") if (Path.home() / ".local" / "bin" / "claude").exists() else "claude"


def build_template() -> str:
    codebook = (DATA_PIPELINE / "codebook_standard6.md").read_text(encoding="utf-8")
    example = json.loads((PIPELINE / "prompt_example" / "client10_labels.json").read_text())
    ex = {"spans": example["spans"], "loops": [{k: v for k, v in lp.items() if k != "loop_id"} for lp in example["loops"]]}
    notes10 = load_notes()[10]
    t = (PIPELINE / "prompts" / "draft_prompt.md").read_text(encoding="utf-8")
    return (t.replace("{codebook}", codebook)
             .replace("{example_notes}", "TARGET notes:\n" + notes_block(notes10))
             .replace("{example_labels}", json.dumps(ex, indent=1, ensure_ascii=False)))


def units(split: str, clients: list[int] | None, chunk: int = CHUNK) -> list[dict]:
    notes = load_notes()
    out = []
    if split == "train":
        groups = json.loads(SPLITS.read_text())
        for c in groups["train_clients"]:
            if clients and c not in clients:
                continue
            idxs = sorted(notes[c])
            for k in range(0, len(idxs), chunk):
                target = idxs[k:k + chunk]
                uid = f"{c}c{k // chunk}" if chunk == CHUNK else f"{c}k{chunk}c{k // chunk}"
                out.append({"unit_id": uid, "client": c, "target": target,
                            "context": idxs[max(0, k - CONTEXT):k], "later": idxs[k + chunk:k + chunk + LATER],
                            "record_last": idxs[-1]})
    else:
        for case in read_jsonl(DATA_PIPELINE / split / f"{split}_cases.jsonl"):
            if clients and case["client"] not in clients:
                continue
            idxs = [n["note_idx"] for n in case["notes"]]
            out.append({"unit_id": case["case_id"], "client": case["client"], "target": idxs, "context": [],
                        "later": [], "record_last": idxs[-1]})
    return out


def render(template: str, unit: dict, notes: dict[int, str]) -> str:
    parts = []
    if unit["context"]:
        parts.append("CONTEXT notes (do not label):\n" + notes_block(notes, unit["context"]))
    parts.append("TARGET notes (label these):\n" + notes_block(notes, unit["target"]))
    if unit["later"]:
        parts.append("LATER notes (only for events of loops opened in TARGET notes):\n" + notes_block(notes, unit["later"]))
    rule = f"for this client that is Note {unit['record_last']}"
    return (template.replace("{last_note_rule}", rule).replace("{client}", str(unit["client"]))
            .replace("{notes}", "\n\n".join(parts)))


def read_clients_file(path) -> list[int]:
    return [int(x) for x in Path(path).read_text().split() if x.strip().isdigit()]


def call_claude(prompt: str, model: str, schema: str, effort: str | None = None, timeout: int = 1800) -> dict:
    cmd = [CLAUDE, "-p", "--model", model, "--tools", "", "--no-session-persistence", "--setting-sources", "",
           "--strict-mcp-config", "--output-format", "json", "--json-schema", schema]
    if effort:
        cmd += ["--effort", effort]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout}s", "seconds": round(time.time() - t0, 1)}
    if p.returncode != 0:
        return {"error": (p.stderr or p.stdout)[-2000:], "seconds": round(time.time() - t0, 1)}
    try:
        res = json.loads(p.stdout)
    except ValueError:
        return {"error": "could not parse CLI output: " + p.stdout[-500:], "seconds": round(time.time() - t0, 1)}
    if res.get("is_error") or "structured_output" not in res:
        return {"error": str(res.get("result") or res)[-2000:], "seconds": round(time.time() - t0, 1)}
    return {"labels": res["structured_output"], "cost_usd": res.get("total_cost_usd"),
            "resolved_models": sorted((res.get("modelUsage") or {}).keys()),
            "seconds": round(time.time() - t0, 1), "session_id": res.get("session_id")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "dev", "test"], required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None, choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--clients", nargs="+", type=int, default=None)
    ap.add_argument("--clients-file", default=None, help="file with client ids, one per line")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--chunk", type=int, default=CHUNK, help="TARGET notes per call (training only)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    model = a.model or MODEL
    effort = a.effort or EFFORT
    if a.clients_file:
        a.clients = (a.clients or []) + read_clients_file(a.clients_file)
    notes_all = load_notes()
    template = build_template()
    schema = (PIPELINE / "schema.json").read_text()
    todo = units(a.split, a.clients, a.chunk)[: a.limit]
    out_dir = DATA_PIPELINE / a.split / "drafts" / DRAFTS
    out_dir.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        p = render(template, todo[0], notes_all[todo[0]["client"]])
        print(p[-4000:])
        print(f"\n[{len(todo)} units; prompt {len(p)} chars]")
        return
    todo = [u for u in todo if not (out_dir / f"{u['unit_id']}.json").exists()]
    print(f"{a.split} ({model}, effort {effort or 'default'}, chunk {a.chunk}): {len(todo)} units to draft", flush=True)

    def work(u: dict) -> str:
        prompt = render(template, u, notes_all[u["client"]])
        r = call_claude(prompt, model, schema, effort)
        if "error" in r:
            r = call_claude(prompt, model, schema, effort)  # one retry
        if "error" in r:
            return f"{u['unit_id']}: ERROR after {r.get('seconds')}s: {r['error'][:200]}"
        (out_dir / f"{u['unit_id']}.json").write_text(json.dumps({**u, "model": model, "effort": effort, **r}, indent=1, ensure_ascii=False))
        return f"{u['unit_id']}: {len(r['labels']['spans'])} spans, {len(r['labels']['loops'])} loops, {r['seconds']}s"

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(work, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.exit(main())
