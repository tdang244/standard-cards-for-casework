# LoRA v2 + DPO on Qwen3-32B (Vista)

Same method as `../../Qwen3-8B/lora_dpo/` (6 sampled cards per training window, scored against the labels, pairs,
DPO beta 0.1, SFT weight 0.1, lr 1e-5, 3 epochs; reference = the v2 adapter before DPO). It starts from the **32B**
LoRA v2 adapter, so `ADAPTER` must always be given. See `../README.md` for the order of work. From this folder:

```
bash tacc_prepare.sh                                         # laptop: data/dpo_windows.jsonl -> ../tacc_upload_dpo/
ADAPTER=../lora_v2/runs/<job>/best sbatch generate_candidates.slurm   # resumable; -> candidates/v2/candidates.jsonl
# laptop: MODEL_DIR=Qwen3-32B python ../../data_pipeline/pipeline/scoring/score_candidates.py --pairs --crisis-pairs
ADAPTER=../lora_v2/runs/<job>/best sbatch train_dpo.slurm    # -> runs/<job>/{best,final,epoch1..3}
sbatch eval_lora.slurm runs/<job>/best [CASES]
```
The number of pairs will differ from the 8B run (181), because the cards are sampled from a different model.
