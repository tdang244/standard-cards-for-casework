#!/bin/bash
#SBATCH --job-name=cards-baseline
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gpu-a100-small
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=00:30:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the baseline/ directory): sbatch run_baseline.slurm [PROMPT_NAME ...]
#   no arguments -> v0_minimal v1_user_draft v2_adjusted v3_three_examples
# Example: sbatch run_baseline.slurm v1_user_draft
# Output: results/baseline-<job id>/{predictions.jsonl,run.json}

set -euo pipefail
source common.sh
prompts=("$@")
if [[ ${#prompts[@]} -eq 0 ]]; then
  prompts=(v0_minimal v1_user_draft v2_adjusted v3_three_examples)
fi
python run_baseline.py --prompts "${prompts[@]}" --local-files-only \
  --output "results/baseline-${SLURM_JOB_ID}"
