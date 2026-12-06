# LoRA v2: the same training, with card style 2

The first run (`../lora/`, train job 3588307, eval job 3589419) learned the card's format, but its Can't tell lines
copied a habit of the training cards: every card had 4 Can't tell lines, 55% of them "was this the same item as
Note N?", and the model filled 4 slots with link questions, often between unrelated items. Version 2 changes only
the training and dev cards. The prompt (`baseline/prompts/lora_v2.txt`), the model, the settings and the scripts
are the same.

| | v1 cards (`lora/data`) | v2 cards (`lora_v2/data`) |
|---|---|---|
| Can't tell lines per card | always 4 | 1 to 4 (1: 1, 2: 11, 3: 44, 4: 57) |
| "Was this the same item?" lines | 55% | 34% (at most 1 per card, plus crises whose link is unclear) |
| "Outcome not written" lines | any item with 3+ later notes | at most 1 per card; needs a later mention or 6+ later notes |
| Seen quotes over 15 words | 71 of 519 | none |
| Training cards | 115 | 113 |

The rules are `style2_cant()` and `STYLE2_MAX_QUOTE` in `data_pipeline/pipeline/cards/render_card.py`
(`python cards/build_train.py --style 2`). Crisis lines were already on 60% of the v1 training cards, so crisis windows
are not repeated.

| File | What it does |
|---|---|
| `tacc_prepare.sh` | Mac: builds `data/` with card style 2, runs the leak check, checks that `baseline/` on TACC is still current, writes `../tacc_upload_v2/lora_v2/` |
| `train_lora.py`, `train_lora.slurm` | the same training as v1 (job name `cards-lora-v2`) |
| `eval_lora.slurm` | the tuned model only; the two untuned conditions are the same as in eval 3589419 (`BASES=1` re-runs them) |
| `tacc_setup.sh` | TACC login node: installs peft, checks the model cache and data, dry run |

## Steps
1. **Mac**, from `Final Project/`:
   ```bash
   cd lora_v2 && bash tacc_prepare.sh && cd ..
   scp -r tacc_upload_v2/lora_v2 <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/
   ```
2. **TACC login node**: `cd /scratch/<alloc>/<user>/final_project_v2/lora_v2 && bash tacc_setup.sh` (ends with READY)
3. **Train**: `sbatch train_lora.slurm`
4. **Evaluate on dev**: `sbatch eval_lora.slurm runs/<train job id>/best`
5. **Copy back and score**, from `Final Project/` on the Mac:
   ```bash
   mkdir -p lora_v2/results lora_v2/runs
   scp -r <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_v2/results/eval-<eval job id> lora_v2/results/
   scp <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_v2/runs/<train job id>/train_log.json lora_v2/runs/
   cd baseline && python3 summarize_rules.py ../lora_v2/results/eval-<eval job id>/tuned --cases ../../data_pipeline/dev/dev_cases.jsonl && cd ..
   cd ../data_pipeline/pipeline && python3 scoring/score_vs_gold.py ../../Qwen3-8B/lora_v2/results/eval-<eval job id>/tuned ../../Qwen3-8B/lora/results/eval-3589419/tuned ../../Qwen3-8B/lora/results/eval-3589419/base_v2
   ```
   `score_vs_gold.py` compares against the dev gold labels, the same answer key as for v1.

Test cases are never copied to TACC by `tacc_prepare.sh`. Run test once, after choosing between v1 and v2 on dev.
