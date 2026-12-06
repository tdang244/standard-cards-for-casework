#!/bin/bash
#SBATCH --job-name=cards-lora-extract
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gpu-a100-small
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=05:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_extract/ directory): sbatch train_lora.slurm [extra train_lora.py flags]
# Same script and settings as lora_v2 (r 16, lr 1e-4, 3 epochs, 8 per step); the target is the item list, not the card.
# Output: runs/<job id>/{best,final,train_log.json}

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source ../baseline/common.sh   # modules, venv, HF_HOME, one GPU
python train_lora.py --local-files-only --output "runs/${SLURM_JOB_ID}" "$@"
