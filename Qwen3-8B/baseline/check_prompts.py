#!/usr/bin/env python3
"""Login-node check, no GPU: render every prompt for every case with the Qwen3 chat template
(non-thinking) and print token counts. Needs the model already downloaded to HF_HOME.

    python check_prompts.py
    python check_prompts.py --prompts v1_user_draft v3_three_examples
"""

from __future__ import annotations

import argparse
from pathlib import Path

from run_baseline import ALL_PROMPTS, MODEL_ID, load_cases, render_prompt

HERE = Path(__file__).resolve().parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=HERE / "data" / "pilot_cases.jsonl")
    ap.add_argument("--prompts", nargs="+", default=ALL_PROMPTS)
    ap.add_argument("--model", default=MODEL_ID)
    args = ap.parse_args()

    print("importing transformers (can take a minute on a login node) ...", flush=True)
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    cases = load_cases(args.cases, None)
    chat = ""
    for name in args.prompts:
        template = (HERE / "prompts" / f"{name}.txt").read_text(encoding="utf-8")
        for case in cases:
            chat = tok.apply_chat_template(
                [{"role": "user", "content": render_prompt(template, case)}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            n = len(tok(chat)["input_ids"])
            print(f"{name:20s} case {case['case_id']:>3s}  {len(case['notes']):2d} notes  {n:6d} tokens", flush=True)
    print("\nend of last rendered prompt (should finish with an empty <think></think> block):")
    print(repr(chat[-160:]))


if __name__ == "__main__":
    main()
