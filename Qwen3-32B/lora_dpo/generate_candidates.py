#!/usr/bin/env python3
"""DPO step 1: sample several cards per training window from the LoRA v2 model (one A100). See README.md.

    python generate_candidates.py --adapter ../lora_v2/runs/<train job id>/best --local-files-only
    python generate_candidates.py --dry-run            # no GPU: counts and the first prompt's length

Reads data/dpo_windows.jsonl (every window of the 30 training clients; made by data_pipeline/pipeline/cards/dpo_windows.py).
For each window it samples --num cards (temperature --temperature, top-p --top-p) in one generate call, with the
Qwen3 chat template in non-thinking mode, the same way the cards were trained and evaluated. Appends one row per
window to <output>/candidates.jsonl (candidates_<i>of<n>.jsonl with --shard): {"case_id", "client", "cards": [...], "n_new_tokens": [...], "hit_max": [...],
"seconds"}. Resumable: windows already in the file are skipped, so a job that hits its time limit can be
resubmitted with the same --output. --shard i/n takes every n-th window (to split the work over several jobs);
each shard writes its own file, and windows done by any file in the folder are skipped.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "baseline"))
from card_parser import strip_think  # noqa: E402

MODEL_ID = "Qwen/Qwen3-32B"


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--windows", type=Path, default=HERE / "data" / "dpo_windows.jsonl")
    ap.add_argument("--adapter", type=Path, default=None, help="LoRA adapter to sample from (the v2 model)")
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--num", type=int, default=6, help="cards per window")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--max-new-tokens", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shard", default="0/1", help="i/n: this job takes windows i, i+n, i+2n, ...")
    ap.add_argument("--limit", type=int, default=None, help="only the first N windows of this shard")
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--local-files-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    i, n = (int(x) for x in a.shard.split("/"))
    rows = read_jsonl(a.windows)[i::n][: a.limit]
    if a.dry_run:
        print(f"{len(rows)} windows in shard {a.shard}, {a.num} cards each = {len(rows) * a.num} cards; "
              f"longest prompt {max(len(r['prompt']) for r in rows)} chars")
        return

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise SystemExit("no CUDA device visible; run on a GPU node (sbatch generate_candidates.slurm)")
    if a.adapter is None:
        raise SystemExit("--adapter is required (the LoRA v2 adapter, e.g. ../lora_v2/runs/<train job id>/best)")

    out_dir = a.output or HERE / "candidates" / (os.environ.get("SLURM_JOB_ID") or datetime.now().strftime("%Y%m%d-%H%M%S"))
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / ("candidates.jsonl" if n == 1 else f"candidates_{i}of{n}.jsonl")  # one file per shard
    done = {r["case_id"] for f in out_dir.glob("candidates*.jsonl") for r in read_jsonl(f)}
    todo = [r for r in rows if r["case_id"] not in done]
    print(f"{len(rows)} windows in shard {a.shard}; {len(done)} already done; {len(todo)} to go", flush=True)

    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=a.local_files_only)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa",
                                                 local_files_only=a.local_files_only).to("cuda")
    from peft import PeftModel
    model = PeftModel.from_pretrained(model, str(a.adapter)).merge_and_unload()
    model.eval()
    print(f"loaded in {time.time() - t0:.0f}s", flush=True)
    (out_dir / "run.json").write_text(json.dumps({
        "args": {k: str(v) for k, v in vars(a).items()}, "adapter": str(a.adapter.resolve()),
        "torch": torch.__version__, "transformers": transformers.__version__, "python": platform.python_version(),
        "gpu": torch.cuda.get_device_name(0), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "started": datetime.now().isoformat(timespec="seconds")}, indent=2))

    torch.manual_seed(a.seed)
    with open(out_path, "a", encoding="utf-8") as out:
        for k, r in enumerate(todo, 1):
            chat = tok.apply_chat_template([{"role": "user", "content": r["prompt"]}], tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
            inputs = tok(chat, return_tensors="pt").to("cuda")
            n_in = inputs["input_ids"].shape[1]
            t1 = time.time()
            with torch.no_grad():
                ids = model.generate(**inputs, do_sample=True, temperature=a.temperature, top_p=a.top_p, top_k=None,
                                     num_return_sequences=a.num, max_new_tokens=a.max_new_tokens,
                                     pad_token_id=tok.pad_token_id or tok.eos_token_id)
            new = ids[:, n_in:]
            pad = tok.pad_token_id or tok.eos_token_id
            lens = [int((row != pad).sum()) for row in new]
            cards = [strip_think(tok.decode(row, skip_special_tokens=True)) for row in new]
            rec = {"case_id": r["case_id"], "client": r["client"], "n_in": n_in, "cards": cards,
                   "n_new_tokens": lens, "hit_max": [x >= a.max_new_tokens for x in lens],
                   "seconds": round(time.time() - t1, 1)}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            print(f"[{k}/{len(todo)}] {r['case_id']}: {a.num} cards, {rec['seconds']}s "
                  f"({(time.time() - t0) / 60:.0f} min so far)", flush=True)
    print(f"done: {out_path}")


if __name__ == "__main__":
    main()
