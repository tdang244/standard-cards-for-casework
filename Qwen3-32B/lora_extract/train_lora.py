#!/usr/bin/env python3
"""LoRA fine-tuning of Qwen3-32B on the Standard 6 cards (one GH200 on TACC Vista, bf16). Run on a GPU node; see README.md.

    python train_lora.py --dry-run                         # no GPU needed: token lengths, what would be trained
    python train_lora.py --output runs/r16 --local-files-only

Data: data/train.jsonl and data/dev.jsonl, rows {"case_id", "client", "prompt", "card", ...} (made by
data_pipeline/pipeline/cards/build_train.py). Each row becomes one chat: user = prompt, assistant = card, rendered with the Qwen3
chat template in non-thinking mode, exactly as run_baseline.py asks at test time. Loss is on the card tokens only.
The dev loss is computed after every epoch; the adapter with the lowest dev loss is saved to <output>/best and the
last one to <output>/final. <output>/train_log.json has the losses and settings.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ID = "Qwen/Qwen3-32B"
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def encode(tok, row: dict, max_len: int) -> dict | None:
    """input_ids and labels (-100 on the prompt) for one row; None if it is longer than max_len."""
    msgs = [{"role": "user", "content": row["prompt"]}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    c_ids = tok(row["card"] + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
    ids = p_ids + c_ids
    if len(ids) > max_len:
        return None
    return {"input_ids": ids, "labels": [-100] * len(p_ids) + c_ids, "case_id": row["case_id"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=Path, default=HERE / "data" / "train.jsonl")
    ap.add_argument("--dev", type=Path, default=HERE / "data" / "dev.jsonl")
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--dropout", type=float, default=0.05)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--grad-accum", type=int, default=8, help="examples per optimizer step (batch size 1)")
    ap.add_argument("--warmup", type=float, default=0.05)
    ap.add_argument("--max-len", type=int, default=8192)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--local-files-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--memory-test", action="store_true",
                    help="forward+backward on the 3 longest training rows, print peak GPU memory, and exit (run this first on 32B)")
    a = ap.parse_args()

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=a.local_files_only)
    train_rows, dev_rows = read_jsonl(a.train), read_jsonl(a.dev)
    overlap = {r["client"] for r in train_rows} & {r["client"] for r in dev_rows}
    if overlap:
        raise SystemExit(f"clients in both train and dev: {sorted(overlap)}")
    train = [e for e in (encode(tok, r, a.max_len) for r in train_rows) if e]
    dev = [e for e in (encode(tok, r, a.max_len) for r in dev_rows) if e]
    lens = sorted(len(e["input_ids"]) for e in train)
    print(f"train {len(train)}/{len(train_rows)} rows, dev {len(dev)}/{len(dev_rows)} (rows over --max-len {a.max_len} dropped); "
          f"train tokens min {lens[0]}, median {lens[len(lens) // 2]}, max {lens[-1]}; "
          f"card tokens median {sorted(sum(l != -100 for l in e['labels']) for e in train)[len(train) // 2]}", flush=True)
    steps = math.ceil(len(train) / a.grad_accum) * a.epochs
    print(f"{a.epochs} epochs x {math.ceil(len(train) / a.grad_accum)} steps = {steps} optimizer steps", flush=True)
    if a.dry_run:
        return

    import torch
    import transformers
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, get_cosine_schedule_with_warmup

    if not torch.cuda.is_available():
        raise SystemExit("no CUDA device visible; run on a GPU node (idev or sbatch)")
    random.seed(a.seed)
    torch.manual_seed(a.seed)
    out = a.output or HERE / "runs" / (os.environ.get("SLURM_JOB_ID") or time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)

    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa",
                                                 local_files_only=a.local_files_only).to("cuda")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=a.alpha, lora_dropout=a.dropout,
                                             target_modules=TARGETS, task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.0)
    sched = get_cosine_schedule_with_warmup(opt, int(a.warmup * steps), steps)

    def loss_of(e: dict) -> torch.Tensor:
        """Mean cross-entropy over the card tokens. Same value as model(..., labels=...).loss, but the logits are only
        computed for the card positions (logits_to_keep), which saves several GB at 32B size and 8k tokens."""
        ids = torch.tensor([e["input_ids"]], device="cuda")
        n_prompt = sum(l == -100 for l in e["labels"])
        logits = model(input_ids=ids, logits_to_keep=len(e["input_ids"]) - n_prompt + 1).logits[0, :-1].float()
        return torch.nn.functional.cross_entropy(logits, ids[0, n_prompt:])

    def dev_loss() -> float:
        model.eval()
        tot, n = 0.0, 0
        with torch.no_grad():
            for e in dev:
                k = sum(l != -100 for l in e["labels"])
                tot += loss_of(e).item() * k
                n += k
        model.train()
        return tot / max(1, n)

    log = {"args": {k: str(v) for k, v in vars(a).items()}, "n_train": len(train), "n_dev": len(dev),
           "torch": torch.__version__, "transformers": transformers.__version__, "python": platform.python_version(),
           "gpu": torch.cuda.get_device_name(0), "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "steps": [], "epochs": []}
    if a.memory_test:
        model.train()   # gradient checkpointing only runs in train mode; without this the test overstates memory
        for e in sorted(train, key=lambda e: -len(e["input_ids"]))[:3]:
            loss_of(e).backward()
            print(f"{len(e['input_ids'])} tokens: peak GPU memory {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB "
                  f"of {torch.cuda.get_device_properties(0).total_memory / 2**30:.1f} GiB", flush=True)
        return
    best = dev_loss()
    log["epochs"].append({"epoch": 0, "dev_loss": best})
    print(f"epoch 0 (no tuning): dev loss {best:.4f}", flush=True)
    best = float("inf")
    model.train()
    step, t0 = 0, time.time()
    for ep in range(1, a.epochs + 1):
        order = list(range(len(train)))
        random.shuffle(order)
        run = 0.0
        for i, j in enumerate(order, 1):
            loss = loss_of(train[j]) / a.grad_accum
            loss.backward()
            run += loss.item()
            if i % a.grad_accum == 0 or i == len(order):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
                step += 1
                log["steps"].append({"step": step, "loss": run, "lr": sched.get_last_lr()[0]})
                if step % 5 == 0:
                    print(f"step {step}/{steps} loss {run:.4f} lr {sched.get_last_lr()[0]:.2e} "
                          f"({time.time() - t0:.0f}s)", flush=True)
                run = 0.0
        dl = dev_loss()
        log["epochs"].append({"epoch": ep, "dev_loss": dl, "seconds": round(time.time() - t0)})
        print(f"epoch {ep}: dev loss {dl:.4f}", flush=True)
        if dl < best:
            best = dl
            model.save_pretrained(out / "best")
            log["best_epoch"] = ep
        (out / "train_log.json").write_text(json.dumps(log, indent=1))
    model.save_pretrained(out / "final")
    (out / "train_log.json").write_text(json.dumps(log, indent=1))
    log["peak_gpu_gib"] = round(torch.cuda.max_memory_allocated() / 2**30, 1)
    (out / "train_log.json").write_text(json.dumps(log, indent=1))
    print(f"done: best dev loss {best:.4f} at epoch {log.get('best_epoch')}; adapters in {out}/best and {out}/final")


if __name__ == "__main__":
    main()
