#!/bin/bash
# Run once on a TACC LOGIN node after uploading lora_v2/ next to the lora/ and baseline/ already there (no GPU needed):
#   cd /scratch/<alloc>/<user>/final_project_32b/lora_v2 && bash tacc_setup.sh
# It installs peft into the baseline venv, checks that Qwen3-32B is already in the HF cache, checks the data
# files, and does a dry run of the training script (token lengths, number of steps). If it ends with
# "READY", submit the job with:  sbatch train_lora.slurm
set -euo pipefail
cd "$(dirname "$0")"
module load python3   # on Vista pick a version after `module spider python3`
source "$WORK/inf385t/venv-vista/bin/activate"   # built by baseline/vista_setup_env.sh (aarch64)
export HF_HOME="$WORK/inf385t/hf"
export RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false

echo "== installing peft (on top of the baseline venv)"
pip install -q -r requirements.txt
python -c "import peft, transformers, torch; print('peft', peft.__version__, '| transformers', transformers.__version__, '| torch', torch.__version__)"

echo "== checking the model is cached (compute nodes have no internet)"
python - <<'EOF'
from huggingface_hub import snapshot_download
p = snapshot_download("Qwen/Qwen3-32B", local_files_only=True)
print("Qwen3-32B cached at", p)
EOF

echo "== checking the data"
for f in data/train.jsonl data/dev.jsonl data/dev_cases.jsonl; do
  [ -s "$f" ] || { echo "missing $f: re-run lora_v2/tacc_prepare.sh on the Mac"; exit 1; }
  echo "$f: $(wc -l < "$f") rows"
done
if ls data | grep -q test; then echo "a test file is in data/: stop"; exit 1; fi
[ -s ../baseline/common.sh ] && [ -s ../baseline/prompts/lora_v2.txt ] || { echo "../baseline/ is missing or incomplete: lora_v2/ must sit next to the baseline/ folder from the first upload"; exit 1; }
mkdir -p logs runs results

echo "== dry run"
python train_lora.py --dry-run --local-files-only
echo "READY: sbatch train_lora.slurm"
