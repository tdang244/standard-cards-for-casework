# LoRA fine-tuning of Qwen3-8B on TACC Lonestar6

Trains a LoRA adapter so Qwen3-8B writes the Standard 6 card (Looked for / Seen / Can't tell / To talk about)
without worked examples in the prompt, then compares it with the untuned model on the same cases.

| File | What it does |
|---|---|
| `tacc_prepare.sh` | Mac: builds `data/` (train, dev, dev cases, pilot cases), runs the leak check, writes `../tacc_upload/` (`lora/` + the 8 `baseline/` files the jobs use) |
| `train_lora.py` | LoRA training (r 16, alpha 32, all attention and MLP projections, lr 1e-4, 3 epochs, 8 examples per step, loss on the card only); keeps the adapter with the lowest dev loss |
| `train_lora.slurm` | the training job (one A100, 3 h limit) |
| `eval_lora.slurm` | writes cards on dev (or pilot) cases with the tuned model and the untuned one, same job |
| `tacc_setup.sh` | TACC login node, once per upload: installs peft, checks the model cache and data, dry run |
| `requirements.txt` | `peft`, on top of the baseline venv |

Data: `train.jsonl` is the 30 training clients cut into 12-note windows (115 cards; Sonnet draft, Opus review, three pattern sweeps after the teammate review, missed-contact check, duplicate-loop merge; near-duplicate windows dropped, at most 10 per client), one row
per window: `prompt` (the lora_v2 prompt with the notes filled in) and `card` (rendered from the labels).
`dev.jsonl` is the 20 dev cases with cards from the dev gold labels, used only for the dev loss.
**Test cases are never copied to TACC by `tacc_prepare.sh`.**

## Steps

Paths below use `/scratch/<alloc>/<user>/final_project`; change them if yours differ. The venv and the Qwen3-8B
cache stay where the baseline set them up (`$WORK/inf385t/venv`, `$WORK/inf385t/hf`).

1. **Mac**, from `lora/`: build the upload folder, then copy its two folders side by side:
   ```bash
   bash tacc_prepare.sh
   ssh <user>@ls6.tacc.utexas.edu "mkdir -p /scratch/<alloc>/<user>/final_project"
   scp -r ../tacc_upload/lora ../tacc_upload/baseline <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project/
   ```
   `baseline/` here is only the 8 files the jobs call (the jobs look for `../baseline/` next to `lora/`); it does
   not touch the baseline you already have on TACC.
2. **TACC login node**: check everything. No GPU is needed.
   ```bash
   cd /scratch/<alloc>/<user>/final_project/lora && bash tacc_setup.sh
   ```
   `tacc_setup.sh` does four things:
   - installs `peft`;
   - checks that Qwen3-8B is in the HF cache;
   - checks the data files, and that no test file is present;
   - runs `train_lora.py --dry-run`.

   It ends with `READY`. If your venv or HF cache is not under `$WORK/inf385t`, edit the paths in `tacc_setup.sh` and `baseline/common.sh`.
3. **Train** (about 1 to 2 hours on one A100):
   ```bash
   sbatch train_lora.slurm               # watch: squeue -u $USER ; tail -f logs/cards-lora-<jobid>.out
   ```
   The log prints the dev loss before tuning (epoch 0) and after each epoch. The best adapter goes to `runs/<jobid>/best`.
4. **Evaluate on dev**: tuned vs untuned, on the same cases, in one job:
   ```bash
   sbatch eval_lora.slurm runs/<train job id>/best
   sbatch eval_lora.slurm runs/<train job id>/best data/pilot_cases.jsonl
   ```
5. **Copy back** to the Mac soon (scratch is purged when unused):
   ```bash
   scp -r <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project/lora/results ./
   scp -r <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project/lora/runs/<jobid> ./runs/
   ```

Optional smoke test, before step 3 (about 10 minutes):
```bash
idev -A <YOUR_TACC_ALLOCATION> -p gpu-a100-small -N 1 -n 1 -t 00:30:00
cd /scratch/<alloc>/<user>/final_project/lora && source ../baseline/common.sh
python train_lora.py --local-files-only --epochs 1 --output runs/smoke
```

## Notes
- One A100 (40 GB) is enough: bf16 weights (~16 GB), LoRA, gradient checkpointing, batch size 1.
- Try other settings with flags, e.g. `sbatch train_lora.slurm --rank 8 --lr 2e-4`.
- Final test numbers need the test cases on TACC once, after all choices are fixed on dev. That step is
  deliberately not in `tacc_prepare.sh`.
