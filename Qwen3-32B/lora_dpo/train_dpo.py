#!/usr/bin/env python3
"""DPO step 4: train the LoRA v2 adapter to prefer the chosen card over the rejected one (one GH200 on TACC Vista, bf16).

    python train_dpo.py --adapter ../lora_v2/runs/<train job id>/best --local-files-only
    python train_dpo.py --dry-run                     # no GPU: token lengths, number of steps

Data: data/pairs.jsonl (made on the Mac by data_pipeline/pipeline/scoring/score_candidates.py --pairs --crisis-pairs), rows
{"case_id", "client", "prompt", "chosen", "rejected", "kind", "split", ...}. Each card is encoded exactly as in
train_lora.py (Qwen3 chat template, non-thinking, card + <|im_end|>), and only the card tokens are scored.

The policy starts as the v2 adapter (trainable). The reference is the same v2 adapter, frozen: its log-probabilities
of every chosen and rejected card are computed once before training. The loss is the standard DPO loss

    -log sigmoid(beta * ((log pi(chosen) - log ref(chosen)) - (log pi(rejected) - log ref(rejected))))

plus --sft-weight times the mean per-token negative log-likelihood of the chosen card (keeps the model from lowering
the probability of good cards along with bad ones). "heldout" pairs (clients never trained on) are scored before
training and after each epoch: preference accuracy = share of pairs where the policy's implicit reward ranks the
chosen card higher (0% before training: the policy is the reference, so every margin is exactly 0). The adapter with the lowest held-out DPO loss is saved to
<output>/best, the last to <output>/final; <output>/dpo_log.json has the losses and settings.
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


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def encode(tok, prompt: str, card: str) -> tuple[list[int], int]:
    """(input ids, number of prompt tokens); the same template as train_lora.encode."""
    chat = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    p_ids = tok(chat, add_special_tokens=False)["input_ids"]
    c_ids = tok(card + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
    return p_ids + c_ids, len(p_ids)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", type=Path, default=HERE / "data" / "pairs.jsonl")
    ap.add_argument("--adapter", type=Path, default=None, help="the LoRA v2 adapter: starting point and reference")
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--sft-weight", type=float, default=0.1)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--grad-accum", type=int, default=8, help="pairs per optimizer step (one pair at a time)")
    ap.add_argument("--warmup", type=float, default=0.1)
    ap.add_argument("--max-len", type=int, default=8192)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--local-files-only", action="store_true")
    ap.add_argument("--device", default="cuda", help="cuda on TACC; cpu only for a local test with a tiny model")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=a.local_files_only)
    rows = read_jsonl(a.pairs)
    data = {"train": [], "heldout": []}
    skipped = 0
    for r in rows:
        c_ids, n_p = encode(tok, r["prompt"], r["chosen"])
        r_ids, _ = encode(tok, r["prompt"], r["rejected"])
        if max(len(c_ids), len(r_ids)) > a.max_len:
            skipped += 1
            continue
        data[r.get("split", "train")].append({"case_id": r["case_id"], "kind": r.get("kind", "general"),
                                              "chosen": c_ids, "rejected": r_ids, "n_prompt": n_p})
    train, held = data["train"], data["heldout"]
    if {r["client"] for r in rows if r.get("split") == "heldout"} & {r["client"] for r in rows if r.get("split") != "heldout"}:
        raise SystemExit("a client is in both the training and the held-out pairs")
    lens = sorted(max(len(e["chosen"]), len(e["rejected"])) for e in train)
    steps = math.ceil(len(train) / a.grad_accum) * a.epochs
    print(f"pairs: {len(train)} train, {len(held)} held out ({skipped} over --max-len {a.max_len} dropped); "
          f"tokens per sequence min {lens[0]}, median {lens[len(lens) // 2]}, max {lens[-1]}; "
          f"{a.epochs} epochs x {math.ceil(len(train) / a.grad_accum)} steps = {steps} optimizer steps", flush=True)
    if a.dry_run:
        return

    import torch
    import torch.nn.functional as F
    import transformers
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, get_cosine_schedule_with_warmup

    if a.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("no CUDA device visible; run on a GPU node (sbatch train_dpo.slurm)")
    if a.adapter is None:
        raise SystemExit("--adapter is required (the LoRA v2 adapter, e.g. ../lora_v2/runs/<train job id>/best)")
    random.seed(a.seed)
    torch.manual_seed(a.seed)
    out = a.output or HERE / "runs" / (os.environ.get("SLURM_JOB_ID") or time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)

    base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa",
                                                local_files_only=a.local_files_only).to(a.device)
    base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    base.enable_input_require_grads()
    base.config.use_cache = False
    model = PeftModel.from_pretrained(base, str(a.adapter), is_trainable=True)
    model.print_trainable_parameters()

    def logp(ids: list[int], n_prompt: int) -> tuple:
        """(sum, mean) log-probability of the card tokens given the prompt."""
        x = torch.tensor([ids], device=a.device)
        n_card = len(ids) - n_prompt
        logits = model(input_ids=x, logits_to_keep=n_card + 1).logits[0, :-1].float()  # predicts tokens n_prompt..end
        lp = torch.log_softmax(logits, -1).gather(-1, x[0, n_prompt:, None]).squeeze(-1)
        return lp.sum(), lp.mean()

    # reference log-probabilities: the v2 adapter before any DPO step (no dropout)
    model.eval()
    t0 = time.time()
    with torch.no_grad():
        for e in train + held:
            e["ref_c"] = logp(e["chosen"], e["n_prompt"])[0].item()
            e["ref_r"] = logp(e["rejected"], e["n_prompt"])[0].item()
    print(f"reference log-probs for {len(train) + len(held)} pairs in {time.time() - t0:.0f}s", flush=True)

    def pair_terms(e: dict) -> tuple:
        pc, pc_mean = logp(e["chosen"], e["n_prompt"])
        pr, _ = logp(e["rejected"], e["n_prompt"])
        margin = (pc - e["ref_c"]) - (pr - e["ref_r"])
        dpo = -F.logsigmoid(a.beta * margin)
        return dpo, -pc_mean, margin

    def evaluate(pairs: list[dict]) -> dict:
        model.eval()
        with torch.no_grad():
            res = [pair_terms(e) for e in pairs]
        model.train()
        if not res:
            return {}
        by_kind = {}
        for e, (_, _, m) in zip(pairs, res):
            by_kind.setdefault(e["kind"], []).append(float(m) > 0)
        return {"dpo_loss": sum(float(d) for d, _, _ in res) / len(res),
                "accuracy": sum(float(m) > 0 for _, _, m in res) / len(res),
                "margin": sum(float(m) for _, _, m in res) / len(res),
                "chosen_nll": sum(float(n) for _, n, _ in res) / len(res),
                "accuracy_by_kind": {k: sum(v) / len(v) for k, v in by_kind.items()}}

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.0)
    sched = get_cosine_schedule_with_warmup(opt, max(1, int(a.warmup * steps)), steps)
    log = {"args": {k: str(v) for k, v in vars(a).items()}, "n_train": len(train), "n_heldout": len(held),
           "torch": torch.__version__, "transformers": transformers.__version__, "python": platform.python_version(),
           "gpu": torch.cuda.get_device_name(0) if a.device == "cuda" else a.device, "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "steps": [], "epochs": []}
    ev = evaluate(held)
    log["epochs"].append({"epoch": 0, "heldout": ev})
    print(f"epoch 0 (v2, before DPO): held-out {json.dumps(ev)}", flush=True)
    best = float("inf")
    model.train()
    step, t0 = 0, time.time()
    for ep in range(1, a.epochs + 1):
        order = list(range(len(train)))
        random.shuffle(order)
        acc = {"dpo": 0.0, "nll": 0.0, "right": 0, "n": 0}
        for i, j in enumerate(order, 1):
            dpo, nll, margin = pair_terms(train[j])
            ((dpo + a.sft_weight * nll) / a.grad_accum).backward()
            acc["dpo"] += dpo.item()
            acc["nll"] += nll.item()
            acc["right"] += margin.item() > 0
            acc["n"] += 1
            if i % a.grad_accum == 0 or i == len(order):
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
                step += 1
                rec = {"step": step, "dpo_loss": acc["dpo"] / acc["n"], "chosen_nll": acc["nll"] / acc["n"],
                       "accuracy": acc["right"] / acc["n"], "lr": sched.get_last_lr()[0]}
                log["steps"].append(rec)
                print(f"step {step}/{steps} dpo {rec['dpo_loss']:.4f} nll {rec['chosen_nll']:.3f} acc {rec['accuracy']:.2f} "
                      f"lr {rec['lr']:.2e} ({time.time() - t0:.0f}s)", flush=True)
                acc = {"dpo": 0.0, "nll": 0.0, "right": 0, "n": 0}
        ev = evaluate(held)
        log["epochs"].append({"epoch": ep, "heldout": ev, "seconds": round(time.time() - t0)})
        print(f"epoch {ep}: held-out {json.dumps(ev)}", flush=True)
        model.save_pretrained(out / f"epoch{ep}")
        if ev and ev["dpo_loss"] < best:
            best = ev["dpo_loss"]
            model.save_pretrained(out / "best")
            log["best_epoch"] = ep
        (out / "dpo_log.json").write_text(json.dumps(log, indent=1))
    model.save_pretrained(out / "final")
    if not held:
        model.save_pretrained(out / "best")
        log["best_epoch"] = a.epochs
    (out / "dpo_log.json").write_text(json.dumps(log, indent=1))
    print(f"done: best held-out DPO loss {best:.4f} at epoch {log.get('best_epoch')}; adapters in {out}/best and {out}/final")


if __name__ == "__main__":
    main()
