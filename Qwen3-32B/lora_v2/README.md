# LoRA v2 on Qwen3-32B (Vista)

Same as `../../Qwen3-8B/lora_v2/` (card style 2, r 16, alpha 32, lr 1e-4, 3 epochs, loss on the card only, best epoch by dev
loss). See `../README.md` for what differs and the order of work. Commands, from this folder:

```
bash tacc_prepare.sh                            # laptop: builds data/, writes ../tacc_upload_v2/ (baseline/ + lora_v2/)
bash tacc_setup.sh                              # Vista login node: checks model cache and data, dry run
python train_lora.py --local-files-only --memory-test   # gh-dev node: peak GPU memory
sbatch train_lora.slurm                         # -> runs/<job>/{best,final,train_log.json}; log has peak_gpu_gib
sbatch eval_lora.slurm runs/<job>/best [CASES]  # -> results/eval-<job>/tuned/predictions.jsonl
```
