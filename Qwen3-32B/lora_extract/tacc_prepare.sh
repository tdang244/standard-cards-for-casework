#!/bin/bash
# Run on your Mac, from the Qwen3-32B/lora_extract/ folder:  bash tacc_prepare.sh
# Builds the item-list training and dev data from the labels, checks it for test/dev leaks, and writes
# ../tacc_upload_extract/ with only the files the Vista jobs use (baseline/ and lora_extract/):
#   scp -r ../tacc_upload_extract/* <user>@vista.tacc.utexas.edu:/scratch/<...>/final_project_32b/
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"      # Qwen3-32B/
REPO="$(dirname "$ROOT")"      # repository root (data_pipeline/, writeup/)
OUT="$ROOT/tacc_upload_extract"
export MODEL_DIR=Qwen3-32B      # the shared pipeline scripts then read/write Qwen3-32B/
cd "$REPO/data_pipeline/pipeline"
python3 cards/build_extract.py                          # train/labels, dev/gold -> lora_extract/data/{train,dev}.jsonl
cp "$REPO/data_pipeline/dev/dev_cases.jsonl" "$HERE/data/"
# train.jsonl must hold no note of a test or dev client (dev.jsonl and dev_cases.jsonl are dev on purpose)
python3 splits/check_splits.py "$HERE/data/train.jsonl"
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
  lora_extract/README.md lora_extract/requirements.txt lora_extract/tacc_setup.sh lora_extract/train_lora.py
  lora_extract/train_lora.slurm lora_extract/eval_lora.slurm lora_extract/prompts/extract.txt
  lora_extract/generate_guarded.py lora_extract/eval_guarded.slurm
  lora_extract/data/train.jsonl lora_extract/data/dev.jsonl lora_extract/data/dev_cases.jsonl
)
for f in "${FILES[@]}"; do [ -s "$f" ] || { echo "missing $f" >&2; exit 1; }; done
rm -rf "$OUT"
for f in "${FILES[@]}"; do mkdir -p "$OUT/$(dirname "$f")"; cp -p "$f" "$OUT/$f"; done
if find "$OUT" -name '*test*' | grep -q .; then echo "a test file is in tacc_upload_extract/: stop" >&2; exit 1; fi
echo "wrote $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files, $(du -sh "$OUT" | cut -f1))"
