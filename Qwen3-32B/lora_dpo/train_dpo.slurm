#!/bin/bash
#SBATCH --job-name=cards-dpo
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=06:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_dpo/ directory): sbatch train_dpo.slurm [extra train_dpo.py flags, e.g. --lr 2e-5 --beta 0.2]
# Starts from the LoRA v2 adapter (also the frozen reference) and trains on data/pairs.jsonl.
# Adapters: runs/<job id>/{best,final,epoch1..3}; log: runs/<job id>/dpo_log.json

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="${ADAPTER:?set ADAPTER=../lora_v2/runs/<32B train job id>/best}"
[ -s "$ADAPTER/adapter_model.safetensors" ] || { echo "no adapter at $ADAPTER (set ADAPTER=...)"; exit 1; }
[ -s data/pairs.jsonl ] || { echo "missing data/pairs.jsonl: upload it from the Mac (lora_dpo/tacc_prepare.sh)"; exit 1; }
source ../baseline/common.sh
python train_dpo.py --adapter "$ADAPTER" --local-files-only --output "runs/${SLURM_JOB_ID}" "$@"
