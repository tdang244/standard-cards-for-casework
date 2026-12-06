#!/bin/bash
# Run on your Mac, from the lora/ folder:  bash tacc_prepare.sh
# Builds the LoRA data, checks it for test/dev leaks, and writes ../tacc_upload/ with only the files the TACC jobs
# use (no test cases, no results):
#   tacc_upload/lora/      training + evaluation scripts and data/
#   tacc_upload/baseline/  the 8 baseline files the jobs call (common.sh, run_baseline.py, card_parser.py,
#                          rule_checker.py, download_model.py, prompts lora_v2 + v2_adjusted + in_prompt_clients)
# Upload both folders side by side (train_lora.slurm sources ../baseline/common.sh):
#   scp -r ../tacc_upload/lora ../tacc_upload/baseline <user>@ls6.tacc.utexas.edu:/scratch/<...>/final_project/
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"      # Qwen3-8B/
REPO="$(dirname "$ROOT")"      # repository root (data_pipeline/, writeup/)
OUT="$ROOT/tacc_upload"
cd "$REPO/data_pipeline/pipeline"
python3 cards/build_train.py                 # train/labels -> train/train.jsonl, and baseline/prompts/lora_v2.txt
python3 cards/build_train.py --split dev     # dev/gold -> dev/dev.jsonl
mkdir -p "$HERE/data"
cp "$REPO/data_pipeline/train/train.jsonl" "$REPO/data_pipeline/dev/dev.jsonl" "$REPO/data_pipeline/dev/dev_cases.jsonl" "$HERE/data/"
cp "$ROOT/baseline/data/pilot_cases.jsonl" "$HERE/data/"
# train.jsonl must hold no note of a test or dev client (dev.jsonl and dev_cases.jsonl are dev on purpose)
python3 splits/check_splits.py "$HERE/data/train.jsonl"
cd "$ROOT"
FILES=(
  baseline/common.sh baseline/run_baseline.py baseline/card_parser.py baseline/rule_checker.py
  baseline/download_model.py                       # only if the Qwen3-8B cache on $WORK is missing
  baseline/prompts/lora_v2.txt baseline/prompts/v2_adjusted.txt baseline/prompts/in_prompt_clients.json
  lora/README.md lora/requirements.txt lora/tacc_setup.sh lora/train_lora.py lora/train_lora.slurm lora/eval_lora.slurm
  lora/data/train.jsonl lora/data/dev.jsonl lora/data/dev_cases.jsonl lora/data/pilot_cases.jsonl
)
for f in "${FILES[@]}"; do [ -s "$f" ] || { echo "missing $f" >&2; exit 1; }; done
rm -rf "$OUT"
for f in "${FILES[@]}"; do mkdir -p "$OUT/$(dirname "$f")"; cp -p "$f" "$OUT/$f"; done
if find "$OUT" -name '*test*' | grep -q .; then echo "a test file is in tacc_upload/: stop" >&2; exit 1; fi
echo "wrote $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files, $(du -sh "$OUT" | cut -f1))"
