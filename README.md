# Standard 6 cards from case notes: prompted vs LoRA vs DPO (Qwen3-8B and Qwen3-32B)

Code for the INF385T final project. Given a window of up to 12 caseworker notes, the model writes a short **card**
for NASW Case Management Standard 6 (Service Planning, Implementation, and Monitoring):

```
Looked for: ...
Seen:        note number + exact quote + what it may show
Can't tell:  what is open or unclear in the notes
To talk about: one question for the caseworker and supervisor
```

We compare a prompted Qwen3-8B baseline with LoRA (v1, v2), LoRA v2 + DPO (final model), and an
extract-then-render model (`Qwen3-8B/`, one A100 on TACC Lonestar6). `Qwen3-32B/` repeats the prompted baseline, LoRA v2,
DPO and extract-then-render on Qwen3-32B (one GH200 on TACC Vista) to test whether a larger model improves the card's
judgment. Labelling and scoring run on a laptop.

**The data is not in this repository.** The notes are synthetic, and a sample of the training, dev and test data is
given with the report (see "Data" below). Everything here is code, prompts, rubrics, configs and summary tables.

## Layout

| Folder | What it holds |
|---|---|
| `data_pipeline/` | Labelling, card-building and scoring pipeline (`data_pipeline/pipeline/`), the annotation rules (`data_pipeline/codebook_standard6.md`), client splits (`data_pipeline/splits.json`). Shared by both models. Start with `data_pipeline/README.md`. (Called `v2/` in our working copy.) |
| `Qwen3-8B/baseline/` | Prompted baseline: prompts (`prompts/`), `run_baseline.py`, the rule checker (`rule_checker.py`), the rule summary (`summarize_rules.py`). |
| `Qwen3-8B/lora/` | LoRA v1 (card style 1): `train_lora.py`, slurm jobs, setup scripts. |
| `Qwen3-8B/lora_v2/` | LoRA v2 (card style 2). Same scripts as `lora/`. |
| `Qwen3-8B/lora_dpo/` | DPO from the LoRA v2 adapter: `generate_candidates.py`, `train_dpo.py`, slurm jobs. |
| `Qwen3-8B/lora_extract/` | Extract-then-render: `train_lora.py`, `generate_guarded.py` (loop guard), `prompts/extract.txt`. |
| `Qwen3-32B/` | The same methods for Qwen3-32B on Vista (`baseline/`, `lora_v2/`, `lora_dpo/`, `lora_extract/`). Start with `Qwen3-32B/README.md`; it lists what differs from 8B. |
| `writeup/` | Combined score tables (`scores_dev_all.md`, `scores_test_all.md`: Qwen3-8B runs; `scores_*_8b_vs_32b.md`, `bootstrap_test_32b.txt`, `qwen3_32b_test_protocol.md`: the Qwen3-32B runs), the paired-bootstrap script (`bootstrap_diffs.py`) and analysis scripts. |
| `sample_data/` | Five examples each from train, dev and test (markdown), and `sample_test_dpo8b_vs_key.md`, `sample_test_dpo32b_vs_key.md`: five test cases with the answer key's card, the LoRA v2 + DPO card (Qwen3-8B, Qwen3-32B) and a line-by-line score. |

## Setup

Python 3.9+ on the laptop; the pipeline scripts use only the standard library.

- **Labelling** (`data_pipeline/pipeline/labelling/draft_labels.py`, `review_opus.py`, `adjudicate_opus.py`, `missed_contact.py`,
  and `label_repair/sweep_opus.py`) calls Claude through the [Claude Code](https://claude.com/claude-code) CLI (`claude -p`):
  Sonnet 5.5 drafts, Opus 5.5 reviews and breaks ties. Install the CLI and log in; no API key is stored here.
- **Training and evaluation, Qwen3-8B** (TACC Lonestar6): `Qwen3-8B/baseline/requirements.txt` plus the folder's own
  `requirements.txt` (`torch`, `transformers==4.57.6`, `accelerate==1.10.0`, `peft`). Download Qwen3-8B once with
  `Qwen3-8B/baseline/download_model.py`.
- **Training and evaluation, Qwen3-32B** (TACC Vista, ARM): `Qwen3-32B/baseline/vista_setup_env.sh` builds the environment;
  see `Qwen3-32B/README.md` for logging in and the order of work.
- **TACC resource information is removed.** The allocation name, user names and scratch/work paths are stripped for
  confidentiality and replaced by placeholders.
- **Slurm scripts** have `#SBATCH --account=<YOUR_TACC_ALLOCATION>`; put your own allocation there. Paths such as
  `/scratch/<alloc>/<user>/...` in the READMEs are placeholders.

## Data

The scripts expect this layout (it is not included):

```
synthetic_notes.csv            one row per note (id, folder_id = client, note_idx, text, ...); built from the raw synthetic notes
data_pipeline/{train,dev,test}/...  labels, cases and card files the pipeline writes
Qwen3-*/lora*/data/            train.jsonl, dev.jsonl built by each folder's tacc_prepare.sh
```

- `train*.jsonl` / `dev*.jsonl` / `test.jsonl`: one row per case, `{case_id, client, note_idxs, prompt, card, ...}`.
  `prompt` is the instruction plus the notes, and `card` is the target card.
- `*_cases.jsonl`: `{case_id, client, split, window, notes: [{note_idx, text}]}`.
- Label files (`data_pipeline/<split>/labels` or `gold/<case>.json`) follow `data_pipeline/pipeline/schema.json`.
- `sample_data/` has five examples each from train, dev and test (markdown), plus five test cases that put the DPO card (8B and 32B) next to the answer key and show how each line is scored.

Test data is never uploaded to TACC by the `tacc_prepare.sh` scripts; they stop if a test file is present.
`data_pipeline/test/MANIFEST.json` holds SHA-256 hashes of the test inputs, and `data_pipeline/pipeline/splits/make_manifest.py --verify` checks them.

## Reproducing the results

Each step lists the exact commands in the folder's README. The steps below are for Qwen3-8B; for Qwen3-32B follow
`Qwen3-32B/README.md`, which uses the same steps. In order:

1. **Labels and cards** (laptop, needs the data and the `claude` CLI): the command list is in `data_pipeline/README.md`
   ("Commands"). `python cards/build_train.py` writes the training, dev and test card files; `python splits/check_splits.py
   <file>` confirms that no dev or test client is in the training data.
2. **Baseline** (`Qwen3-8B/baseline/README.md`): `python run_baseline.py --prompts v2_adjusted ...` on a GPU node, then
   `python summarize_rules.py <results dir> --cases <cases file>`.
3. **LoRA v1 / v2** (`Qwen3-8B/lora/README.md`, `Qwen3-8B/lora_v2/README.md`): `bash tacc_prepare.sh`, copy to TACC,
   `bash tacc_setup.sh`, `sbatch train_lora.slurm`, `sbatch eval_lora.slurm runs/<job>/best`.
   Settings: r 16, alpha 32, all attention and MLP projections, lr 1e-4, 3 epochs, 8 examples per step, loss on
   the card only; the adapter with the lowest dev loss is kept.
4. **DPO** (`Qwen3-8B/lora_dpo/README.md`): `sbatch generate_candidates.slurm` (6 sampled cards per window), score them with
   `data_pipeline/pipeline/scoring/score_candidates.py`, build pairs, then `sbatch train_dpo.slurm`. DPO beta 0.1, SFT term weight 0.1,
   lr 1e-5, 3 epochs (60 steps); the job took about 34 minutes on one A100. The epoch with the lowest held-out DPO
   loss is kept.
5. **Extract-then-render** (`Qwen3-8B/lora_extract/README.md`): same training script on item lists; `generate_guarded.py`
   runs generation with the loop guard and `data_pipeline/pipeline/cards/extract_to_cards.py` renders the cards.
6. **Scoring** (laptop, from `data_pipeline/pipeline/`):
   ```bash
   python3 ../../Qwen3-8B/baseline/summarize_rules.py <results dir> --cases ../test/test_cases.jsonl   # format rules, no key
   python3 scoring/score_vs_gold.py <dir1> <dir2> ... --split test --out ../../writeup/scores_test_all.md  # content vs key
   ```
   The 95% intervals in the report: `python3 writeup/bootstrap_diffs.py <run A> <run B>` (B minus A, 5,000 paired resamples;
   each run folder holds `predictions.jsonl` and the `gold_scores.csv` that `score_vs_gold.py` writes).
   Each `<dir>` holds a run's `predictions.jsonl`; the combined tables from our Qwen3-8B runs are in `writeup/`.
   For the 32B folder, set `MODEL_DIR=Qwen3-32B` before running the `data_pipeline/pipeline/` scripts that read or write model folders
   (`build_train.py`, `build_extract.py`, `score_candidates.py`, `extract_to_cards.py`, `score_vs_gold.py`).

Offline unit tests (need the data present): `python3 Qwen3-8B/baseline/test_rule_checker.py`,
`cd data_pipeline/pipeline && python3 tests/test_codebook.py && python3 tests/test_pipeline.py`.

## Evaluation rubrics and judge prompts

| What | Where |
|---|---|
| Labelling rules given to Claude at every step (the rubric) | `data_pipeline/codebook_standard6.md` |
| Draft, review and tie-break (judge) prompts | `data_pipeline/pipeline/prompts/draft_prompt.md`, `review_prompt.md`, `adjudicate_prompt.md` |
| Error-pattern sweep prompts | `data_pipeline/pipeline/prompts/sweep_patterns.md`, `sweep_patterns_r3.md` |
| Automatic label checks | `data_pipeline/pipeline/labelling/auto_checks.py` |
| Format rules for a card (no key needed) | `Qwen3-8B/baseline/rule_checker.py` (same file in `Qwen3-32B/baseline/`) |
| Content scores against the answer key | `data_pipeline/pipeline/scoring/score_vs_gold.py` |
| Dev and test answer key (no human check) | `data_pipeline/pipeline/labelling/build_gold.py` |
| Prompts for the models (prompted baseline, trained models, extract model) | `Qwen3-8B/baseline/prompts/`, `Qwen3-8B/lora_extract/prompts/extract.txt` (copies in `Qwen3-32B/`) |

The prompted-baseline files `v2_adjusted.txt` and `v3_three_examples.txt` contain a few worked examples with note
text from training clients.
