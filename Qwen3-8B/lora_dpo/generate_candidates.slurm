#!/bin/bash
#SBATCH --job-name=cards-dpo-gen
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gpu-a100-small
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_dpo/ directory): sbatch generate_candidates.slurm [extra generate_candidates.py flags]
# Samples 6 cards for each of the 173 training windows from the LoRA v2 adapter into candidates/v2/candidates.jsonl.
# Resumable: if the job hits its time limit, submit it again and it continues where it stopped.

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="${ADAPTER:-../lora_v2/runs/3590629/best}"
[ -s "$ADAPTER/adapter_model.safetensors" ] || { echo "no adapter at $ADAPTER (set ADAPTER=...)"; exit 1; }
source ../baseline/common.sh
python generate_candidates.py --adapter "$ADAPTER" --local-files-only --output candidates/v2 "$@"
