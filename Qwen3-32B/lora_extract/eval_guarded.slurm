#!/bin/bash
#SBATCH --job-name=cards-extract-guard
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=06:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_extract/ directory): sbatch eval_guarded.slurm runs/<train job id>/best [cases.jsonl]
# Same model, prompt and greedy decoding as eval_lora.slurm, plus the loop guard (generate_guarded.py): writes
# results/eval-<job id>/extract_guarded/predictions.jsonl. Resubmitting with OUT=results/eval-<old id> skips cases
# already done.

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="$(cd "$1" && pwd)"
OUT="${OUT:-results/eval-${SLURM_JOB_ID}}"
source ../baseline/common.sh
cd "$SLURM_SUBMIT_DIR"
CASES="${2:-}"   # optional: a cases file (e.g. test_run/test_cases.jsonl); default: data/dev_cases.jsonl
python generate_guarded.py --adapter "$ADAPTER" --local-files-only --output "$OUT/extract_guarded" ${CASES:+--cases "$(cd "$(dirname "$CASES")" && pwd)/$(basename "$CASES")"}
echo "done: $OUT"
