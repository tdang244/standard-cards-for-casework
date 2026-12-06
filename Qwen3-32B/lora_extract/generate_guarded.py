#!/usr/bin/env python3
"""Dev eval of the extract model with a loop guard (one A100, greedy, the same prompt and decoding as run_baseline.py).

    python generate_guarded.py --adapter runs/<train job id>/best --local-files-only
    python generate_guarded.py --test-guard          # no GPU: replays the guard on the item lists of eval-3597373

Why: in the first eval (eval-3597373), 6 of the 20 greedy item lists got stuck repeating Evidence lines until the
5,000-token limit and never reached Items. No training list repeats a line (0 of about 6,500), and the longest
Evidence section in training has 40 lines, so a repeat means the model is stuck, not that the case needs it.

The guard watches each line as it is written. A section is stuck once it has 3 repeated lines (an Evidence line with
the same note, cue and quote as an earlier one; an item with the same note, type and item; a later mention already
under the same item) or passes its line limit (--max-evidence, --max-items). Stuck in Evidence: the text is cut
before the third repeat, earlier repeats are dropped, and the model continues from there plus "Items:". Stuck in
Items: the list ends before the third repeat. Single repeats are only dropped (dedupe), never cut after.
Everything else is the model's own greedy output. predictions.jsonl has the same fields as run_baseline.py (the list
is in "raw_output"), plus "guard": what the guard did. Then on the Mac: data_pipeline/pipeline/cards/extract_to_cards.py.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "baseline"))
MODEL_ID = "Qwen/Qwen3-32B"

_EV = re.compile(r'^- Note (\d+) \| cue (\d) \| \w+ \| "(.*)" \|')
_IT = re.compile(r"^- Note (\d+) \| (\w+) \| item: (.+?) \|")
_MENTION = re.compile(r'^\s+- Note (\d+) \| (\w+) \| (\w+) \| "(.*)" \|')


def _key(line: str, part: str):
    """("ev"|"it"|"men", key) for a list line, None for anything else."""
    if part == "Evidence:" and (m := _EV.match(line)):
        return "ev", (m[1], m[2], " ".join(m[3].lower().split()))
    if part == "Items:" and (m := _MENTION.match(line)):
        return "men", (m[1], m[2], m[3], " ".join(m[4].lower().split()))
    if part == "Items:" and (m := _IT.match(line)):
        return "it", (m[1], m[2], " ".join(m[3].lower().split()))
    return None


def check(text: str, max_evidence: int = 45, max_items: int = 35, max_repeats: int = 3):
    """Look at the complete lines of `text`. None if fine, else (cut, action): keep text[:cut]; action is
    "to_items" (go on with Items:) or "stop" (end the list there). A section is stuck once it has `max_repeats`
    repeated lines or passes its line limit; single repeats are only dropped later (dedupe)."""
    pos, part = 0, None
    seen = {"ev": set(), "it": set(), "men": set()}
    reps = {"Evidence:": 0, "Items:": 0}
    n = {"ev": 0, "it": 0}
    for line in text.split("\n")[:-1]:  # the last piece is not finished yet
        start, pos = pos, pos + len(line) + 1
        if line.strip() in ("Evidence:", "Items:"):
            part = line.strip()
            continue
        k = _key(line, part)
        if k is None:
            continue
        kind, key = k
        if kind == "it":
            seen["men"] = set()
        if kind in n:
            n[kind] += 1
        dup = key in seen[kind]
        seen[kind].add(key)
        reps[part] += dup
        over = (kind == "ev" and n["ev"] > max_evidence) or (kind == "it" and n["it"] > max_items)
        if reps[part] >= max_repeats or over:
            return start, "to_items" if part == "Evidence:" else "stop"
    return None


def dedupe(text: str) -> tuple[str, int]:
    """Drop repeated Evidence lines and repeated items (with their mentions); returns (text, lines dropped)."""
    out, part, dropped, skip = [], None, 0, False
    seen = {"ev": set(), "it": set(), "men": set()}
    for line in text.split("\n"):
        if line.strip() in ("Evidence:", "Items:"):
            part, skip = line.strip(), False
            out.append(line)
            continue
        k = _key(line, part)
        if k is None:
            if not (skip and line.startswith("  ")):
                out.append(line)
            else:
                dropped += 1
            continue
        kind, key = k
        if kind == "men" and skip:
            dropped += 1
            continue
        if kind == "it":
            seen["men"], skip = set(), key in seen["it"]
        if key in seen[kind]:
            dropped += 1
            continue
        seen[kind].add(key)
        out.append(line)
    return "\n".join(out), dropped


def guarded(gen, max_new: int, max_evidence: int, max_items: int) -> tuple[str, list, int, bool]:
    """gen(prefix, budget, watch) -> (new text, n new tokens, ended by itself). watch(text) -> bool stops early."""
    prefix, events, used = "", [], 0
    for _ in range(4):
        watch = lambda t: check(t, max_evidence, max_items) is not None
        new, n, ended = gen(prefix, max_new - used, watch)
        used += n
        text = prefix + new
        hit = check(text + "\n", max_evidence, max_items)  # +"\n": the last line counts once it is complete
        if hit is None:
            return text, events, used, used >= max_new and not ended
        cut, action = hit
        events.append({"action": action, "at_char": cut, "line": text[cut:].split("\n", 1)[0][:120]})
        text = text[:cut]
        if action == "stop" or used >= max_new:
            return text.rstrip("\n"), events, used, False
        if "\nItems:" in text:  # already in Items: the evidence limit cannot trigger again
            return text.rstrip("\n"), events, used, False
        prefix = dedupe(text.rstrip("\n"))[0] + "\nItems:\n"
    return prefix.rstrip("\n"), events, used, False


def test_guard(path: Path) -> None:
    """Replay the guard on finished outputs: where would it have cut, and does it leave the good lists alone?"""
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    for r in rows:
        t = r["raw_output"]
        hit = check(t + "\n")
        n_lines = t.count("\n") + 1
        if hit is None:
            print(f"{r['case_id']:>5}: not stuck ({n_lines} lines, {r.get('n_new_tokens')} tokens); "
                  f"{dedupe(t)[1]} repeated lines dropped")
        else:
            cut, action = hit
            kept = t[:cut].count("\n")
            print(f"{r['case_id']:>5}: {action} after {kept} of {n_lines} lines; repeated: {t[cut:].split(chr(10), 1)[0][:90]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=HERE / "data" / "dev_cases.jsonl")
    ap.add_argument("--prompt", type=Path, default=HERE / "prompts" / "extract.txt")
    ap.add_argument("--adapter", type=Path, default=None)
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--max-new-tokens", type=int, default=5000)
    ap.add_argument("--max-evidence", type=int, default=45, help="training lists have at most 40 Evidence lines")
    ap.add_argument("--max-items", type=int, default=35, help="training lists have at most 29 items")
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--local-files-only", action="store_true")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--test-guard", type=Path, nargs="?", const=HERE / "results" / "eval-3597373" / "extract" / "predictions.jsonl")
    a = ap.parse_args()
    if a.test_guard:
        test_guard(a.test_guard)
        return

    from run_baseline import load_cases, render_prompt  # the same case loading and prompt as the first eval
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, StoppingCriteria, StoppingCriteriaList

    if a.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("no CUDA device visible; run on a GPU node (sbatch eval_guarded.slurm)")
    if a.adapter is None:
        raise SystemExit("--adapter is required (e.g. runs/<train job id>/best)")
    template = a.prompt.read_text(encoding="utf-8")
    cases = load_cases(a.cases, a.limit)
    out_dir = a.output or HERE / "results" / f"eval-{os.environ.get('SLURM_JOB_ID') or datetime.now().strftime('%Y%m%d-%H%M%S')}" / "extract_guarded"
    out_dir.mkdir(parents=True, exist_ok=True)
    pred = out_dir / "predictions.jsonl"
    done = {json.loads(l)["case_id"] for l in pred.read_text().splitlines() if l.strip()} if pred.exists() else set()

    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=a.local_files_only)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16 if a.device == "cuda" else torch.float32,
                                                 attn_implementation="sdpa", local_files_only=a.local_files_only).to(a.device)
    from peft import PeftModel
    model = PeftModel.from_pretrained(model, str(a.adapter)).merge_and_unload()
    model.eval()
    print(f"loaded in {time.time() - t0:.0f}s", flush=True)
    (out_dir / "run.json").write_text(json.dumps({
        "args": {k: str(v) for k, v in vars(a).items()}, "decoding": "greedy", "enable_thinking": False,
        "torch": torch.__version__, "transformers": transformers.__version__, "python": platform.python_version(),
        "gpu": torch.cuda.get_device_name(0) if a.device == "cuda" else a.device,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "started": datetime.now().isoformat(timespec="seconds")}, indent=2))
    nl_ids = {i for i in range(len(tok)) if "\n" in tok.decode([i])} if len(tok) < 200000 else None

    class Watch(StoppingCriteria):
        def __init__(self, n_in: int, prefix: str, watch):
            self.n_in, self.prefix, self.watch = n_in, prefix, watch

        def __call__(self, input_ids, scores, **kw):
            last = int(input_ids[0, -1])
            if nl_ids is not None and last not in nl_ids:
                return torch.zeros(1, dtype=torch.bool, device=input_ids.device)
            text = self.prefix + tok.decode(input_ids[0, self.n_in:], skip_special_tokens=True)
            return torch.tensor([self.watch(text)], device=input_ids.device)

    for k, case in enumerate(cases, 1):
        if case["case_id"] in done:
            continue
        chat = tok.apply_chat_template([{"role": "user", "content": render_prompt(template, case)}], tokenize=False,
                                       add_generation_prompt=True, enable_thinking=False)

        def gen(prefix: str, budget: int, watch):
            ids = tok(chat + prefix, return_tensors="pt", add_special_tokens=False).to(a.device)
            n_in = ids["input_ids"].shape[1]
            with torch.no_grad():
                out = model.generate(**ids, do_sample=False, max_new_tokens=max(1, budget),
                                     stopping_criteria=StoppingCriteriaList([Watch(n_in, prefix, watch)]),
                                     pad_token_id=tok.pad_token_id or tok.eos_token_id)
            new = out[0, n_in:]
            ended = len(new) > 0 and int(new[-1]) in {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
            return tok.decode(new, skip_special_tokens=True), int(len(new)), ended

        t1 = time.time()
        text, events, used, hit_max = guarded(gen, a.max_new_tokens, a.max_evidence, a.max_items)
        text, n_dropped = dedupe(text)
        if n_dropped:
            events.append({"action": "dedupe", "lines_dropped": n_dropped})
        row = {"case_id": case["case_id"], "prompt": "extract", "n_notes": len(case["notes"]), "raw_output": text,
               "card": text, "n_new_tokens": used, "hit_max_new_tokens": hit_max, "guard": events,
               "seconds": round(time.time() - t1, 1)}
        with open(pred, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"[{k}/{len(cases)}] {case['case_id']}: {used} tokens, guard {[e['action'] for e in events] or 'not needed'}, "
              f"{row['seconds']}s", flush=True)
    print(f"done: {pred}")


if __name__ == "__main__":
    main()
