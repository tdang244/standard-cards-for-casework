#!/bin/bash
# Run once on a TACC LOGIN node after uploading lora_dpo/ next to lora_v2/ and baseline/ (no GPU needed):
#   cd /scratch/<alloc>/<user>/final_project_32b/lora_dpo && bash tacc_setup.sh
# Checks the venv, the model cache, the v2 adapter and the data, and does a dry run: of train_dpo.py once
# data/pairs.jsonl is there (second upload), otherwise of generate_candidates.py (first upload).
# It ends with "READY" and the job to submit.
set -euo pipefail
cd "$(dirname "$0")"
module load python3   # on Vista pick a version after `module spider python3`
source "$WORK/inf385t/venv-vista/bin/activate"   # built by baseline/vista_setup_env.sh (aarch64)
export HF_HOME="$WORK/inf385t/hf"
export RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false

echo "== checking peft (already installed for lora_v2)"
pip install -q -r requirements.txt
python -c "import peft, transformers, torch; print('peft', peft.__version__, '| transformers', transformers.__version__, '| torch', torch.__version__)"

echo "== checking the model is cached"
python - <<'PY'
from huggingface_hub import snapshot_download
print("Qwen3-32B cached at", snapshot_download("Qwen/Qwen3-32B", local_files_only=True))
PY

echo "== checking the v2 adapter and the data"
ADAPTER="${ADAPTER:?set ADAPTER=../lora_v2/runs/<32B train job id>/best}"
[ -s "$ADAPTER/adapter_model.safetensors" ] || { echo "no LoRA v2 adapter at $ADAPTER: is lora_dpo/ next to lora_v2/?"; exit 1; }
echo "adapter: $ADAPTER"
[ -s data/dpo_windows.jsonl ] || { echo "missing data/dpo_windows.jsonl: re-run lora_dpo/tacc_prepare.sh on the Mac"; exit 1; }
echo "data/dpo_windows.jsonl: $(wc -l < data/dpo_windows.jsonl) windows"
[ -s data/pairs.jsonl ] && echo "data/pairs.jsonl: $(wc -l < data/pairs.jsonl) pairs"
if ls data | grep -q -E 'test|dev'; then echo "a dev or test file is in data/: stop"; exit 1; fi
[ -s ../baseline/card_parser.py ] && [ -s ../baseline/common.sh ] || { echo "../baseline/ is missing: lora_dpo/ must sit next to baseline/"; exit 1; }
mkdir -p logs candidates

echo "== dry run"
if [ -s data/pairs.jsonl ]; then
  [ -s ../lora_v2/data/dev_cases.jsonl ] || { echo "missing ../lora_v2/data/dev_cases.jsonl (the eval job reads the dev cases there)"; exit 1; }
  mkdir -p runs results
  python train_dpo.py --dry-run --local-files-only
  echo "READY: sbatch train_dpo.slurm"
else
  python generate_candidates.py --dry-run
  echo "READY: sbatch generate_candidates.slurm"
fi
