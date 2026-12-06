#!/bin/bash
# Run on your Mac, from the lora_v2/ folder:  bash tacc_prepare.sh
# Builds the card-style-2 training and dev data, checks it for test/dev leaks, and writes ../tacc_upload_v2/lora_v2/
# with only the files the TACC jobs use. The baseline/ files the jobs call are unchanged since the first upload, so
# lora_v2/ goes next to the lora/ and baseline/ folders already on TACC:
#   scp -r ../tacc_upload_v2/lora_v2 <user>@ls6.tacc.utexas.edu:/scratch/<...>/final_project_v2/
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"      # Qwen3-8B/
REPO="$(dirname "$ROOT")"      # repository root (data_pipeline/, writeup/)
OUT="$ROOT/tacc_upload_v2"
cd "$REPO/data_pipeline/pipeline"
python3 cards/build_train.py --style 2                 # train/labels -> train/train_style2.jsonl
python3 cards/build_train.py --split dev --style 2     # dev/gold -> dev/dev_style2.jsonl
mkdir -p "$HERE/data"
cp "$REPO/data_pipeline/train/train_style2.jsonl" "$HERE/data/train.jsonl"
cp "$REPO/data_pipeline/dev/dev_style2.jsonl" "$HERE/data/dev.jsonl"
cp "$REPO/data_pipeline/dev/dev_cases.jsonl" "$ROOT/baseline/data/pilot_cases.jsonl" "$HERE/data/"
# train.jsonl must hold no note of a test or dev client (dev.jsonl and dev_cases.jsonl are dev on purpose)
python3 splits/check_splits.py "$HERE/data/train.jsonl"
# the jobs use ../baseline/ from the first upload: it must still match this checkout
for f in common.sh run_baseline.py card_parser.py rule_checker.py prompts/lora_v2.txt prompts/v2_adjusted.txt prompts/in_prompt_clients.json; do
  cmp -s "$ROOT/baseline/$f" "$ROOT/tacc_upload/baseline/$f" || { echo "baseline/$f changed since the first upload: upload tacc_upload/baseline again" >&2; exit 1; }
done
cd "$ROOT"
FILES=(
  lora_v2/README.md lora_v2/requirements.txt lora_v2/tacc_setup.sh lora_v2/train_lora.py lora_v2/train_lora.slurm
  lora_v2/eval_lora.slurm
  lora_v2/data/train.jsonl lora_v2/data/dev.jsonl lora_v2/data/dev_cases.jsonl lora_v2/data/pilot_cases.jsonl
)
for f in "${FILES[@]}"; do [ -s "$f" ] || { echo "missing $f" >&2; exit 1; }; done
rm -rf "$OUT"
for f in "${FILES[@]}"; do mkdir -p "$OUT/$(dirname "$f")"; cp -p "$f" "$OUT/$f"; done
if find "$OUT" -name '*test*' | grep -q .; then echo "a test file is in tacc_upload_v2/: stop" >&2; exit 1; fi
echo "wrote $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files, $(du -sh "$OUT" | cut -f1))"
