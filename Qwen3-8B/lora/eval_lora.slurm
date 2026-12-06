#!/bin/bash
#SBATCH --job-name=cards-lora-eval
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gpu-a100-small
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora/ directory): sbatch eval_lora.slurm runs/<train job id>/best [CASES_FILE]
#   CASES_FILE defaults to data/dev_cases.jsonl; data/pilot_cases.jsonl also works.
# Writes cards for the tuned model (prompt lora_v2, no retry) AND the untuned model with the same prompt and
# with the baseline prompt v2_adjusted, so before/after are compared on the same cases in one job:
#   results/eval-<job id>/{tuned,base_same_prompt,base_v2}/predictions.jsonl

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="$(cd "$1" && pwd)"
CASES="$(cd "$(dirname "${2:-data/dev_cases.jsonl}")" && pwd)/$(basename "${2:-data/dev_cases.jsonl}")"
OUT="$(pwd)/results/eval-${SLURM_JOB_ID}"
source ../baseline/common.sh
cd ../baseline
python run_baseline.py --cases "$CASES" --prompts lora_v2 --adapter "$ADAPTER" --no-retry --local-files-only --output "$OUT/tuned"
python run_baseline.py --cases "$CASES" --prompts lora_v2 --no-retry --local-files-only --output "$OUT/base_same_prompt"
python run_baseline.py --cases "$CASES" --prompts v2_adjusted --no-retry --local-files-only --output "$OUT/base_v2"
echo "done: $OUT"
