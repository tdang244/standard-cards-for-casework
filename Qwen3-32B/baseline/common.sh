# Shared setup for the baseline job. Sourced by run_baseline.slurm; do not run it directly.
cd "$SLURM_SUBMIT_DIR"
module load python3   # on Vista pick a version after `module spider python3`
source "$WORK/inf385t/venv-vista/bin/activate"   # built by baseline/vista_setup_env.sh (aarch64)
export HF_HOME="$WORK/inf385t/hf"
export PYTHONUNBUFFERED=1  # so logs/ shows progress while the job runs
# The HF tokenizer (Rust) starts a thread pool; keep it at one thread so it also works under
# per-user thread limits (e.g. login nodes). Cost is negligible: we tokenize one prompt at a time.
export RAYON_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false
# Use exactly one GPU. On a node where several are visible (e.g., idev on a whole
# node), use only the first one.
gpus="${CUDA_VISIBLE_DEVICES:-0}"
export CUDA_VISIBLE_DEVICES="${gpus%%,*}"  # keep only the first, e.g. "0,1,2" -> "0"
echo "Using GPU $CUDA_VISIBLE_DEVICES (visible before: ${gpus})"
mkdir -p logs results
nvidia-smi --query-gpu=name,memory.total --format=csv
