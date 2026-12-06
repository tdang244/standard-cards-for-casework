#!/bin/bash
#SBATCH --job-name=cards-extract-eval
#SBATCH --account=<YOUR_TACC_ALLOCATION>
#SBATCH --partition=gh      # Vista GH200; use gh-dev (max 2 h) for smoke tests
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=06:00:00  # estimate for 32B (~4x the 8B jobs); adjust after a gh-dev smoke test
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#
# Usage (from the lora_extract/ directory): sbatch eval_lora.slurm runs/<train job id>/best [CASES_FILE]
#   CASES_FILE defaults to data/dev_cases.jsonl (the 20 dev cases).
# Writes the model's item lists (prompt prompts/extract.txt, greedy, no retry) to results/eval-<job id>/extract/.
# The cards are written from the lists on the Mac (data_pipeline/pipeline/cards/extract_to_cards.py). If the job stops at its time
# limit, submit it again with the same output: cases already done are skipped (set OUT=results/eval-<old id>).

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
ADAPTER="$(cd "$1" && pwd)"
CASES="$(cd "$(dirname "${2:-data/dev_cases.jsonl}")" && pwd)/$(basename "${2:-data/dev_cases.jsonl}")"
OUT="$(pwd)/${OUT:-results/eval-${SLURM_JOB_ID}}"
PROMPTS="$(pwd)/prompts"
source ../baseline/common.sh
cd ../baseline
python run_baseline.py --cases "$CASES" --prompt-dir "$PROMPTS" --prompts extract --adapter "$ADAPTER" --no-retry \
  --max-new-tokens 5000 --local-files-only --output "$OUT/extract"
echo "done: $OUT"
