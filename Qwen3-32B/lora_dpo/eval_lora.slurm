#!/bin/bash
#SBATCH --job-name=cards-dpo-eval
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=04:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_dpo/ directory): sbatch eval_lora.slurm runs/<DPO job id>/best [CASES_FILE]
#   CASES_FILE defaults to ../lora_v2/data/dev_cases.jsonl (the 20 dev cases, already on TACC).
# Writes cards for the tuned model (prompt lora_v2, no retry) to results/eval-<job id>/tuned/predictions.jsonl.
# With BASES=1 (sbatch --export=ALL,BASES=1 ...) it also re-runs the two untuned conditions.

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="$(cd "$1" && pwd)"
CASES="$(cd "$(dirname "${2:-../lora_v2/data/dev_cases.jsonl}")" && pwd)/$(basename "${2:-../lora_v2/data/dev_cases.jsonl}")"
OUT="$(pwd)/results/eval-${SLURM_JOB_ID}"
source ../baseline/common.sh
cd ../baseline
python run_baseline.py --cases "$CASES" --prompts lora_v2 --adapter "$ADAPTER" --no-retry --local-files-only --output "$OUT/tuned"
# The two untuned conditions do not depend on the training cards and use greedy decoding, so they are the same as
# in the first eval (lora/results/eval-3589419). Set BASES=1 to run them again anyway.
if [ "${BASES:-0}" = 1 ]; then
python run_baseline.py --cases "$CASES" --prompts lora_v2 --no-retry --local-files-only --output "$OUT/base_same_prompt"
python run_baseline.py --cases "$CASES" --prompts v2_adjusted --no-retry --local-files-only --output "$OUT/base_v2"
fi
echo "done: $OUT"
