#!/bin/bash
# Run once on a Vista LOGIN node (no GPU needed) to build the Python environment for the Qwen3-32B jobs:
#   bash vista_setup_env.sh
# Vista's GH200 nodes have an ARM (aarch64) CPU, so the x86 wheels used on Lonestar6 do not apply: torch must be an
# aarch64 CUDA build. The versions below match the 8B runs (transformers 4.57.6, accelerate 1.10.0); peft is installed
# by each folder's tacc_setup.sh. Check each step on your first run: module names and wheel indexes can change.
set -euo pipefail
module load python3   # run `module spider python3` and pin a version you have verified
python3 -m venv "$WORK/inf385t/venv-vista"
source "$WORK/inf385t/venv-vista/bin/activate"
pip install --upgrade pip
# torch 2.8 aarch64 + CUDA 12.8 wheel from the PyTorch index (the default PyPI aarch64 wheel may be CPU-only)
pip install "torch>=2.3,<3" --index-url https://download.pytorch.org/whl/cu128
pip install "transformers==4.57.6" "accelerate==1.10.0" huggingface_hub
python - <<'PY'
import platform, torch, transformers
print("machine", platform.machine(), "| torch", torch.__version__, "| transformers", transformers.__version__)
print("built with CUDA", torch.version.cuda, "(cuda.is_available() is False on a login node; check it on a gh-dev node)")
PY
echo "Next: HF_HOME=\$WORK/inf385t/hf python download_model.py   # Qwen3-32B, ~65 GB, on the login node (no internet on compute nodes)"
