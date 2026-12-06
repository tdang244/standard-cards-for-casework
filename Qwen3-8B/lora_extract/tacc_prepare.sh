#!/bin/bash
# Run on your Mac, from the lora_extract/ folder:  bash tacc_prepare.sh
# Builds the item-list training and dev data from the labels, checks it for test/dev leaks, and writes
# ../tacc_upload_extract/lora_extract/ with only the files the TACC jobs use (it goes next to lora_v2/ and baseline/):
#   scp -r ../tacc_upload_extract/lora_extract <user>@ls6.tacc.utexas.edu:/scratch/<...>/final_project_v2/
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"      # Qwen3-8B/
REPO="$(dirname "$ROOT")"      # repository root (data_pipeline/, writeup/)
OUT="$ROOT/tacc_upload_extract"
cd "$REPO/data_pipeline/pipeline"
python3 cards/build_extract.py                          # train/labels, dev/gold -> lora_extract/data/{train,dev}.jsonl
cp "$REPO/data_pipeline/dev/dev_cases.jsonl" "$HERE/data/"
# train.jsonl must hold no note of a test or dev client (dev.jsonl and dev_cases.jsonl are dev on purpose)
python3 splits/check_splits.py "$HERE/data/train.jsonl"
# the eval job uses ../baseline/ from the first upload: it must still match this checkout
for f in common.sh run_baseline.py card_parser.py rule_checker.py; do
  cmp -s "$ROOT/baseline/$f" "$ROOT/tacc_upload/baseline/$f" || { echo "baseline/$f changed since the first upload: upload tacc_upload/baseline again" >&2; exit 1; }
done
cd "$ROOT"
FILES=(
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
