#!/bin/bash
# Run once on a TACC LOGIN node after uploading lora_extract/ next to lora_v2/ and baseline/ (no GPU needed):
#   cd /scratch/<alloc>/<user>/final_project_32b/lora_extract && bash tacc_setup.sh
# Checks peft, the cached model and the data, then dry-runs training and the eval prompt. If it ends with
# "READY", submit the job with:  sbatch train_lora.slurm
set -euo pipefail
cd "$(dirname "$0")"
module load python3   # on Vista pick a version after `module spider python3`
source "$WORK/inf385t/venv-vista/bin/activate"   # built by baseline/vista_setup_env.sh (aarch64)
export HF_HOME="$WORK/inf385t/hf"
export RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false

echo "== peft (on top of the baseline venv)"
pip install -q -r requirements.txt
python -c "import peft, transformers, torch; print('peft', peft.__version__, '| transformers', transformers.__version__, '| torch', torch.__version__)"

echo "== checking the model is cached (compute nodes have no internet)"
python - <<'PY'
from huggingface_hub import snapshot_download
print("Qwen3-32B cached at", snapshot_download("Qwen/Qwen3-32B", local_files_only=True))
PY

echo "== checking the data"
for f in data/train.jsonl data/dev.jsonl data/dev_cases.jsonl prompts/extract.txt; do
  [ -s "$f" ] || { echo "missing $f: re-run lora_extract/tacc_prepare.sh on the Mac"; exit 1; }
  echo "$f: $(wc -l < "$f") lines"
done
if ls data | grep -q test; then echo "a test file is in data/: stop"; exit 1; fi
[ -s ../baseline/common.sh ] && [ -s ../baseline/run_baseline.py ] || { echo "../baseline/ is missing: lora_extract/ must sit next to the baseline/ folder"; exit 1; }
mkdir -p logs runs results

echo "== dry run: training"
python train_lora.py --dry-run --local-files-only
echo "== dry run: eval prompt"
(cd ../baseline && python run_baseline.py --cases ../lora_extract/data/dev_cases.jsonl --prompt-dir ../lora_extract/prompts --prompts extract --dry-run | head -3)
echo "READY: sbatch train_lora.slurm"
