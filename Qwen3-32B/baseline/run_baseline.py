#!/usr/bin/env python3
"""Run the prompted baseline (no tuning) on client cases and save the raw cards.

One generation per (case, prompt file), plus one retry if the card breaks a hard rule (--no-retry to turn off).
The first output is the baseline (`card`); the retry is saved next to it. Greedy decoding, Qwen3 non-thinking mode.
Outputs in --output: predictions.jsonl (one line per case x prompt) and run.json.
Re-running with the same --output skips (case, prompt) pairs already in predictions.jsonl.

    python run_baseline.py --dry-run                                   # no GPU: render prompts only
    python run_baseline.py --prompts v1_user_draft --local-files-only  # on a GPU node
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time
from datetime import datetime
from pathlib import Path

import re

from card_parser import parse_card, strip_think
from rule_checker import check_card, feedback_text, hard_violations

HERE = Path(__file__).resolve().parent
MODEL_ID = "Qwen/Qwen3-32B"
ALL_PROMPTS = ["v0_minimal", "v1_user_draft", "v2_adjusted", "v3_three_examples"]


def client_of(case: dict) -> str:
    """Client id of a case: windows are named like '63w1'."""
    m = re.match(r"\d+", str(case.get("client", case["case_id"])))
    return m.group(0) if m else str(case["case_id"])


def generate_with_retry(case: dict, template: str, gen, retry: bool = True) -> dict:
    """One generation, rule check, and (if a hard rule failed and retry is on) one retry.

    `gen(messages)` returns {"raw", "chat", "n_in", "n_new", "seconds", "hit_max"} or {"error", "n_in"}.
    The first output stays in `card` / `parsed` (that is the baseline); the retry is stored next to it and
    `final_card` is the retry only if it has fewer hard violations.
    """
    note_text = {n["note_idx"]: n["text"] for n in case["notes"]}
    messages = [{"role": "user", "content": render_prompt(template, case)}]
    g1 = gen(messages)
    row = {"n_input_tokens": g1["n_in"]}
    if "error" in g1:
        row["error"] = g1["error"]
        return row
    card = strip_think(g1["raw"])
    violations = check_card(card, note_text)
    hard = hard_violations(violations)
    row.update(
        raw_output=g1["raw"], card=card, n_new_tokens=g1["n_new"], hit_max_new_tokens=g1["hit_max"],
        seconds=g1["seconds"], parsed=parse_card(card, note_text), rendered_input=g1["chat"],
        violations_raw=violations, retried=False, final_card=card, final_source="raw",
    )
    if retry and hard:
        g2 = gen(messages + [{"role": "assistant", "content": card}, {"role": "user", "content": feedback_text(violations)}])
        if "error" in g2:
            row["retry_error"] = g2["error"]
        else:
            card2 = strip_think(g2["raw"])
            violations2 = check_card(card2, note_text)
            row.update(
                retried=True, retry_raw_output=g2["raw"], retry_card=card2, retry_n_new_tokens=g2["n_new"],
                retry_hit_max_new_tokens=g2["hit_max"], retry_seconds=g2["seconds"],
                retry_parsed=parse_card(card2, note_text), violations_retry=violations2,
            )
            if len(hard_violations(violations2)) < len(hard):
                row.update(final_card=card2, final_source="retry")
    return row


def load_cases(path: Path, limit: int | None) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for case in cases:
        # Collapse embedded newlines so each note is one line, as in the prompt examples.
        for note in case["notes"]:
            note["text"] = " ".join(note["text"].split())
        case["notes"].sort(key=lambda n: n["note_idx"])
    return cases[:limit] if limit else cases


def render_prompt(template: str, case: dict) -> str:
    notes_block = "\n".join(f"[{n['note_idx']}] {n['text']}" for n in case["notes"])
    if template.count("{notes}") != 1:
        raise SystemExit("prompt file must contain {notes} exactly once")
    return template.replace("{notes}", notes_block)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def done_pairs(pred_path: Path) -> set[tuple[str, str]]:
    if not pred_path.exists():
        return set()
    rows = (json.loads(line) for line in pred_path.read_text(encoding="utf-8").splitlines() if line.strip())
    return {(r["case_id"], r["prompt"]) for r in rows if not r.get("error")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=HERE / "data" / "pilot_cases.jsonl")
    ap.add_argument("--prompts", nargs="+", default=ALL_PROMPTS, help="names of files in prompts/ (without .txt)")
    ap.add_argument("--prompt-dir", type=Path, default=HERE / "prompts")
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--revision", default=None, help="HF commit hash to pin; default is whatever is cached")
    ap.add_argument("--limit", type=int, default=None, help="only the first N cases")
    ap.add_argument("--max-new-tokens", type=int, default=1500)
    ap.add_argument("--max-input-tokens", type=int, default=24000)
    ap.add_argument("--local-files-only", action="store_true", help="never hit the network (use on compute nodes)")
    ap.add_argument("--dry-run", action="store_true", help="render prompts and exit; no model, no GPU")
    ap.add_argument("--retry", action=argparse.BooleanOptionalAction, default=True,
                    help="check each card against the rules and retry once if a hard rule failed (default on); the raw first output is always saved")
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--adapter", type=Path, default=None,
                    help="a LoRA adapter folder (from ../lora/train_lora.py) to load on top of the model")
    args = ap.parse_args()

    cases = load_cases(args.cases, args.limit)
    templates = {}
    for name in args.prompts:
        p = args.prompt_dir / f"{name}.txt"
        if not p.exists():
            raise SystemExit(f"missing prompt file: {p}")
        templates[name] = p.read_text(encoding="utf-8")

    if args.dry_run:
        for name, template in templates.items():
            for case in cases:
                text = render_prompt(template, case)
                print(f"[{name}] case {case['case_id']}: {len(case['notes'])} notes, {len(text)} chars")
        first = render_prompt(templates[args.prompts[0]], cases[0])
        print("\n--- tail of first rendered prompt ---\n" + first[-1200:])
        return

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise SystemExit("no CUDA device visible; run on a GPU node (idev or sbatch)")

    tag = os.environ.get("SLURM_JOB_ID") or datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = args.output or HERE / "results" / f"baseline-{tag}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pred_path = out_dir / "predictions.jsonl"
    already = done_pairs(pred_path)

    print(f"loading {args.model} ...", flush=True)
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(args.model, revision=args.revision, local_files_only=args.local_files_only)
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        revision=args.revision,
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        local_files_only=args.local_files_only,
    ).to("cuda")
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, str(args.adapter))
        model = model.merge_and_unload()  # same speed as the base model
    model.eval()
    load_seconds = time.time() - t0
    print(f"loaded in {load_seconds:.0f}s", flush=True)

    run_info = {
        "args": {k: str(v) for k, v in vars(args).items()},
        "model": args.model,
        "model_snapshot": getattr(model.config, "_commit_hash", None),
        "enable_thinking": False,
        "decoding": "greedy",
        "prompt_sha256": {n: sha256(args.prompt_dir / f"{n}.txt") for n in templates},
        "cases_sha256": sha256(args.cases),
        "rule_checker_sha256": sha256(HERE / "rule_checker.py"),
        "adapter": str(args.adapter) if args.adapter else None,
        "adapter_sha256": sha256(args.adapter / "adapter_model.safetensors") if args.adapter else None,
        "retry": args.retry,
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "python": platform.python_version(),
        "gpu": torch.cuda.get_device_name(0),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "load_seconds": round(load_seconds, 1),
        "started": datetime.now().isoformat(timespec="seconds"),
    }
    (out_dir / "run.json").write_text(json.dumps(run_info, indent=2), encoding="utf-8")

    def gen(messages: list[dict]) -> dict:
        chat = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        inputs = tok(chat, return_tensors="pt").to("cuda")
        n_in = inputs["input_ids"].shape[1]
        if n_in > args.max_input_tokens:
            return {"error": f"input {n_in} tokens exceeds --max-input-tokens {args.max_input_tokens}", "n_in": n_in}
        t1 = time.time()
        with torch.no_grad():
            out_ids = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                top_k=None,
                pad_token_id=tok.pad_token_id or tok.eos_token_id,
            )
        new_ids = out_ids[0, n_in:]
        return {"raw": tok.decode(new_ids, skip_special_tokens=True), "chat": chat, "n_in": n_in,
                "n_new": int(new_ids.shape[0]), "hit_max": int(new_ids.shape[0]) >= args.max_new_tokens,
                "seconds": round(time.time() - t1, 1)}

    in_prompt_file = args.prompt_dir / "in_prompt_clients.json"  # {prompt name: [client ids shown as examples]}
    in_prompt = json.loads(in_prompt_file.read_text()) if in_prompt_file.exists() else {}

    with open(pred_path, "a", encoding="utf-8") as out:
        for name, template in templates.items():
            for case in cases:
                key = (case["case_id"], name)
                if key in already:
                    print(f"skip {key} (already done)")
                    continue
                row = {"case_id": case["case_id"], "prompt": name, "n_notes": len(case["notes"]),
                       "example_in_prompt": client_of(case) in {str(c) for c in in_prompt.get(name, [])}}
                row.update(generate_with_retry(case, template, gen, retry=args.retry))
                if "error" in row:
                    print(f"{key}: {row['error']}", flush=True)
                else:
                    n_hard = sum(v["hard"] for v in row["violations_raw"])
                    print(f"{key}: {row['n_new_tokens']} new tokens in {row['seconds']}s, hard violations {n_hard}"
                          + (f", retry -> {sum(v['hard'] for v in row['violations_retry'])}" if row["retried"] else "")
                          + f", flags={row['parsed']['flags']}", flush=True)
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()

    run_info["finished"] = datetime.now().isoformat(timespec="seconds")
    (out_dir / "run.json").write_text(json.dumps(run_info, indent=2), encoding="utf-8")
    print("wrote", pred_path)


if __name__ == "__main__":
    main()
