# Qwen3-32B on TACC Vista

The same three trained methods as in `../Qwen3-8B/` (LoRA v2, LoRA v2 + DPO, extract-then-render) and the prompted
baseline, run on **Qwen/Qwen3-32B** to test whether a larger model improves the card's judgment. Data, splits, prompts,
hyperparameters, scoring and the loop guard are the same as for 8B; only the model, the machine and a few memory
safeguards change. Read `../Qwen3-8B/*/README.md` for what each step does; this file lists what is different.
Shared data and scoring code is in `../data_pipeline/` (set `MODEL_DIR=Qwen3-32B` so its scripts read and write this
folder; the `tacc_prepare.sh` scripts here do that for you).

## What differs from Qwen3-8B

| | Qwen3-8B (`../Qwen3-8B/`) | Qwen3-32B (this folder) |
|---|---|---|
| Model | `Qwen/Qwen3-8B` | `Qwen/Qwen3-32B` (~65 GB in bf16) |
| Machine | Lonestar6, one A100 40 GB (x86) | Vista, one GH200 (~96 GB GPU, ARM `aarch64` CPU) |
| Queue | `gpu-a100-small` | `gh` (and `gh-dev`, max 2 h, for smoke tests) |
| Environment | `python3/3.9.7`, venv from `baseline/requirements.txt` | `baseline/vista_setup_env.sh` builds an aarch64 venv (CUDA torch wheel) |
| Training loss | `model(..., labels=...).loss` | same value, but logits are computed for the card tokens only (`logits_to_keep`), to save memory |
| Memory check | none | `train_lora.py --memory-test` prints peak GPU memory on the 3 longest rows (runs in `model.train()`) |
| DPO adapter | default `../lora_v2/runs/<8B job>/best` | `ADAPTER=` must be set, so an 8B adapter can never be loaded by mistake |
| Walltimes | as used for 8B | longer estimates in each `*.slurm` (adjust after the smoke test) |
| Included | `baseline/`, `lora/` (v1), `lora_v2/`, `lora_dpo/`, `lora_extract/` | `baseline/` (job files only), `lora_v2/`, `lora_dpo/`, `lora_extract/` |

Not changed: LoRA r 16, alpha 32, lr 1e-4, 3 epochs, 8 examples per step, `--max-len 8192`, DPO beta 0.1, SFT weight 0.1,
lr 1e-5, 3 epochs, thinking off, greedy decoding. If `--max-len` has to be lowered to fit memory, report how many
training windows are dropped (the script prints it) and say so next to the 32B results.

The laptop-side tools (`summarize_rules.py`, `make_cases.py`, reports) stay in `../Qwen3-8B/baseline/`.

## Logging in to Vista

1. Be added to the Vista allocation (the PI adds you in the TACC portal) and have MFA set up on your TACC account.
2. `ssh <taccusername>@vista.tacc.utexas.edu` (TACC password, then the MFA code).
3. On the login node: check the allocation and balance (`/usr/local/etc/taccinfo`), the file systems (`$HOME`, `$SCRATCH`,
   `$WORK`) and the queues (`qlimits`).
4. Interactive GPU node for tests: `idev -A <YOUR_TACC_ALLOCATION> -p gh-dev -N 1 -n 1 -t 01:00:00`.
   Jobs are billed for at least 15 minutes. Compute nodes have no internet, so download the model first.
5. Put `#SBATCH --account=<YOUR_TACC_ALLOCATION>` in each `*.slurm` (it is a placeholder).

## Order of work

1. **Environment and model (Vista login node):** upload this folder (`scp -r Qwen3-32B <user>@vista.tacc.utexas.edu:/scratch/<...>/`),
   then `bash baseline/vista_setup_env.sh` and `HF_HOME=$WORK/inf385t/hf python baseline/download_model.py`.
   The aarch64 torch wheel is the least tested part of this folder: check `torch.cuda.is_available()` on a `gh-dev` node.
2. **Smoke test (`gh-dev`):** from `lora_v2/`, `bash tacc_setup.sh` (dry run), then
   `python train_lora.py --local-files-only --memory-test`. Peak memory must be well under ~96 GB. If it is not,
   lower `--max-len` first; use 4-bit loading only as a last resort (bitsandbytes on aarch64 is untested).
3. **Prompted baseline:** `sbatch baseline/run_baseline.slurm` with the dev cases, then the test cases.
4. **LoRA v2:** `bash tacc_prepare.sh` on the laptop, upload, `sbatch train_lora.slurm`, `sbatch eval_lora.slurm runs/<job>/best`.
5. **DPO:** `ADAPTER=../lora_v2/runs/<job>/best sbatch generate_candidates.slurm`, copy `candidates/` back, score them with
   `MODEL_DIR=Qwen3-32B python ../../data_pipeline/pipeline/scoring/score_candidates.py --pairs --crisis-pairs`, upload `data/pairs.jsonl`,
   then `ADAPTER=... sbatch train_dpo.slurm`.
6. **Extract-then-render:** `lora_extract/`: `sbatch train_lora.slurm`, `sbatch eval_guarded.slurm`, then render the cards on the laptop with
   `MODEL_DIR=Qwen3-32B python ../../data_pipeline/pipeline/cards/extract_to_cards.py <results>/extract_guarded`.
7. **Score** exactly as for 8B (`../README.md`, "Scoring"): `summarize_rules.py` for the format rules and `score_vs_gold.py`
   for the content, on the same 40 test cases, so the 8B and 32B columns are comparable.

Test data stays on the laptop except for the hash-checked procedure used for 8B (`../data_pipeline/test/MANIFEST.json`).
Only dev cases are uploaded by the `tacc_prepare.sh` scripts, which stop if a test file is present.

## Test-set run

The test cases are never part of the uploaded folders. For the final test run we followed the 8B procedure
(`../Qwen3-8B/lora_extract/README.md`, "test set"): check `data_pipeline/test/MANIFEST.json` with
`python data_pipeline/pipeline/splits/make_manifest.py --verify`, copy `test_cases.jsonl` once into a throw-away `test_run/` folder
on Vista, run each model once (greedy decoding, no retry; `eval_lora.slurm`, `eval_guarded.slurm`), copy the predictions
back, and delete `test_run/`. The checkpoints and the claim we tested were written down before the run
(`../writeup/qwen3_32b_test_protocol.md`).

## Results

Scored with the same scripts as the 8B runs. The tables are in `../writeup/`: `scores_test_8b_vs_32b.md`,
`scores_dev_8b_vs_32b.md` and `scores_dev_dpo_8b_vs_32b.md`. The paired bootstrap intervals in the report
(`../writeup/bootstrap_test_32b.txt`) come from `../writeup/bootstrap_diffs.py`.

## Status and what we learned running it

All four methods (prompted, LoRA v2, LoRA v2 + DPO, extract-then-render) were run on Vista (one GH200, torch 2.11.0 with
CUDA 12.8, transformers 4.57.6). Peak GPU memory was 68.9 GiB (LoRA v2) and 74.2 GiB (extract) at `--max-len 8192`, so
no `--max-len` change and no 4-bit loading was needed. Two things that are easy to get wrong:

- `train_lora.py --memory-test` must run in training mode, because gradient checkpointing only switches on in
  `model.train()`. Without it the test runs out of memory even though training fits.
- The TACC `sbatch` prints a banner, so `$(sbatch --parsable ...)` does not return a clean job id. To chain jobs, copy the
  id by hand: `sbatch --dependency=afterok:<id> ...` (check with `scontrol show job <id> | grep Dependency`).
