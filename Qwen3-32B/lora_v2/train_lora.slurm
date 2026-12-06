#!/bin/bash
#SBATCH --job-name=cards-lora-v2
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=08:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_v2/ directory): sbatch train_lora.slurm [extra train_lora.py flags]
#   e.g. sbatch train_lora.slurm --rank 8 --epochs 2
# Output: runs/<job id>/{best,final,train_log.json}

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source ../baseline/common.sh   # modules, venv, HF_HOME, one GPU (it cd's to $SLURM_SUBMIT_DIR, i.e. here)
python train_lora.py --local-files-only --output "runs/${SLURM_JOB_ID}" "$@"
