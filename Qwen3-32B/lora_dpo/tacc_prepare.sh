#!/bin/bash
# Run on your Mac, from the Qwen3-32B/lora_dpo/ folder:  bash tacc_prepare.sh
# Builds data/dpo_windows.jsonl (prompts for every window of the 30 training clients), checks it for test/dev
# leaks, and writes ../tacc_upload_dpo/ with only the files the Vista jobs use (baseline/ and lora_dpo/). It goes next to
# the lora_v2/ folder on Vista (the jobs sample from the 32B LoRA v2 adapter in ../lora_v2/runs/):
#   scp -r ../tacc_upload_dpo/* <user>@vista.tacc.utexas.edu:/scratch/<...>/final_project_32b/
# Uploading again later (with data/pairs.jsonl) adds the new files and leaves candidates/ on Vista as it is.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"      # Qwen3-32B/
REPO="$(dirname "$ROOT")"      # repository root (data_pipeline/, writeup/)
OUT="$ROOT/tacc_upload_dpo"
export MODEL_DIR=Qwen3-32B      # the shared pipeline scripts then read/write Qwen3-32B/
cd "$REPO/data_pipeline/pipeline"
python3 cards/dpo_windows.py                            # train/labels -> train/dpo_windows.jsonl
mkdir -p "$HERE/data"
cp "$REPO/data_pipeline/train/dpo_windows.jsonl" "$HERE/data/"
python3 splits/check_splits.py "$HERE/data/dpo_windows.jsonl"   # no note of a dev or test client
# second upload: the pairs made by score_candidates.py --pairs --crisis-pairs (not rebuilt here)
if [ -s "$HERE/data/pairs.jsonl" ]; then python3 splits/check_splits.py "$HERE/data/pairs.jsonl"; fi
cd "$ROOT"
FILES=(
  baseline/common.sh
  baseline/run_baseline.py
  baseline/run_baseline.slurm
  baseline/card_parser.py
  baseline/rule_checker.py
  baseline/download_model.py
  baseline/requirements.txt
  baseline/vista_setup_env.sh
  baseline/prompts/lora_v2.txt
  baseline/prompts/v2_adjusted.txt
  baseline/prompts/in_prompt_clients.json
  lora_dpo/README.md lora_dpo/requirements.txt lora_dpo/tacc_setup.sh
  lora_dpo/generate_candidates.py lora_dpo/generate_candidates.slurm
  lora_dpo/train_dpo.py lora_dpo/train_dpo.slurm lora_dpo/eval_lora.slurm
  lora_dpo/data/dpo_windows.jsonl
)
[ -s lora_dpo/data/pairs.jsonl ] && FILES+=(lora_dpo/data/pairs.jsonl)
for f in "${FILES[@]}"; do [ -s "$f" ] || { echo "missing $f" >&2; exit 1; }; done
rm -rf "$OUT"
for f in "${FILES[@]}"; do mkdir -p "$OUT/$(dirname "$f")"; cp -p "$f" "$OUT/$f"; done
if find "$OUT" -name '*test*' -o -name '*dev*' | grep -q .; then echo "a dev or test file is in tacc_upload_dpo/: stop" >&2; exit 1; fi
echo "wrote $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files, $(du -sh "$OUT" | cut -f1))"
