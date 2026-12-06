#!/bin/bash
#SBATCH --job-name=cards-dpo-gen
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=12:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_dpo/ directory): sbatch generate_candidates.slurm [extra generate_candidates.py flags]
# Samples 6 cards for each of the 173 training windows from the LoRA v2 adapter into candidates/v2/candidates.jsonl.
# Resumable: if the job hits its time limit, submit it again and it continues where it stopped.

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="${ADAPTER:?set ADAPTER=../lora_v2/runs/<32B train job id>/best}"
[ -s "$ADAPTER/adapter_model.safetensors" ] || { echo "no adapter at $ADAPTER (set ADAPTER=...)"; exit 1; }
source ../baseline/common.sh
python generate_candidates.py --adapter "$ADAPTER" --local-files-only --output candidates/v2 "$@"
