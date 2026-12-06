# LoRA extract: find the items first, then let code write the card

Every model so far wrote the card in one pass and learned its judgment only indirectly, from 113-115 finished
cards. Its format is right, but crises and open items are still missed (v2 raised 2 of the 12 crises on the dev
answer key cards; DPO's crisis pairs did not carry over to new clients). This model learns the judgment directly:
it reads the 12 notes and writes the **item list** the cards are made from (the evidence quotes with their cues,
the missed contacts, every item set up or started, with its later mentions). The card is then written from that
list by `data_pipeline/pipeline/cards/render_card.py`, the same code that wrote every training card from Claude's labels.

| | v2 (one pass) | extract (this folder) |
|---|---|---|
| Qwen writes | the card | the item list (median about 2,100 tokens) |
| Learned from | 113 cards | 173 item lists (every window of the 30 training clients) with about 22 evidence lines and 15 items each |
| Card written by | Qwen | `render_card.render`, card style 2 (as v2) |
| Training | `train_lora.py`, r 16, lr 1e-4, 3 epochs, 8 per step | the same script and settings (66 steps) |

The item-list format is in `data_pipeline/pipeline/cards/extract_format.py` and the prompt in `prompts/extract.txt` (no worked
examples, like the v2 prompt). The model writes no loop states: code works them out from the later mentions, and
applies the window rules (terminal note, a retry needs a missed contact) to the model's list just as to the labels.
Quotes the model gets slightly wrong (spacing, capitals) are matched to the note; lines that still don't match the
note are dropped and counted.

Checks on the Mac (`build_extract.py`, `extract_to_cards.py`): the item list of every training and dev window
renders back to exactly its card (173/173, 20/20); dev item lists built from the labels give exactly the dev cards;
lists with lines dropped and quotes broken still give valid cards. `check_splits.py` finds no dev or test note in
the training data.

**Ceiling to keep in mind.** The dev answer key is written in card style 1. Even a perfect item list rendered in
style 2 overlaps the key's Can't tell 49% (v2: 26%) and raises 10 of its 12 crises, because style 2 keeps at most
one "same item?" line and two crisis lines. `extract_to_cards.py --style 1` writes style-1 cards for comparison.

## Steps
1. **Mac**, from `Final Project/`:
   ```bash
   cd lora_extract && bash tacc_prepare.sh && cd ..
   scp -r tacc_upload_extract/lora_extract <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/
   ```
2. **TACC login node** (ends with READY):
   ```bash
   cd /scratch/<alloc>/<user>/final_project_v2/lora_extract && bash tacc_setup.sh
   ```
3. **Train** (66 steps on sequences of about 4,000 tokens; time limit 5 h):
   ```bash
   sbatch train_lora.slurm            # watch: tail -f logs/cards-lora-extract-<jobid>.out
   ```
4. **Dev eval** (20 item lists of about 2,100 tokens each, greedy; time limit 4 h):
   ```bash
   sbatch eval_lora.slurm runs/<train job id>/best
   ```
   If it stops at the limit: `sbatch --export=ALL,OUT=results/eval-<eval id> eval_lora.slurm runs/<train job id>/best`
   (cases already done are skipped).
5. **Copy back** to the Mac, from `Final Project/`:
   ```bash
   mkdir -p lora_extract/results lora_extract/runs/<train job id>
   scp -r <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_extract/results/eval-<eval id> lora_extract/results/
   scp <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_extract/runs/<train job id>/train_log.json lora_extract/runs/<train job id>/
   ```
6. **Write the cards and score them** (Mac, from `data_pipeline/pipeline`):
   ```bash
   python3 cards/extract_to_cards.py ../../Qwen3-8B/lora_extract/results/eval-<eval id>/extract
   python3 cards/extract_to_cards.py ../../Qwen3-8B/lora_extract/results/eval-<eval id>/extract --style 1
   python3 scoring/score_vs_gold.py ../../Qwen3-8B/lora_extract/results/eval-<eval id>/extract_cards ../../Qwen3-8B/lora_extract/results/eval-<eval id>/extract_cards_style1 ../../Qwen3-8B/lora_v2/results/eval-3590751/tuned ../../Qwen3-8B/lora/results/eval-3589419/tuned ../../Qwen3-8B/lora/results/eval-3589419/base_v2 --out ../../Qwen3-8B/lora_extract/results/eval-<eval id>/gold_scores_vs_v2.md
   cd ../../Qwen3-8B/baseline && python3 summarize_rules.py ../lora_extract/results/eval-<eval id>/extract_cards --cases ../../data_pipeline/dev/dev_cases.jsonl
   ```
   `extract_cards/parse_report.md` shows, per case, how many evidence lines, items and crisis items the model
   listed against the dev labels, and how many of its lines or quotes had to be dropped.

## Rerun with the loop guard (after eval-3597373)
In the first dev eval, 6 of the 20 greedy lists got stuck repeating Evidence lines until the 5,000-token limit and
never reached Items (cases 67, 130, 64w1, 76w2, 82w2, 82w4), and case 41 got stuck repeating an item. No training
list repeats a line, so `generate_guarded.py` (same model, prompt and greedy decoding) stops a section once it has
3 repeated lines: stuck in Evidence, it cuts there and lets the model continue with "Items:"; stuck in Items, it
ends the list. Single repeats are dropped. Replayed on the first eval's outputs, it steps in on exactly those 7
cases and leaves the other 13 as they were (apart from 5 single repeated lines dropped); it never touches a
training or dev target list.

1. **Mac**: `cd lora_extract && bash tacc_prepare.sh && cd ..`, then the same `scp` as in step 1 (the trained
   adapter in `runs/` on TACC is left as it is).
2. **TACC**, from `lora_extract/`: `sbatch eval_guarded.slurm runs/3597127/best` (about an hour).
3. **Mac**: copy back `results/eval-<id>`, then from `data_pipeline/pipeline`:
   ```bash
   python3 cards/extract_to_cards.py ../../Qwen3-8B/lora_extract/results/eval-<id>/extract_guarded
   python3 scoring/score_vs_gold.py ../../Qwen3-8B/lora_extract/results/eval-<id>/extract_cards ../../Qwen3-8B/lora_extract/results/eval-3597373/extract_cards ../../Qwen3-8B/lora_dpo/results/eval-3597033/tuned ../../Qwen3-8B/lora_v2/results/eval-3590751/tuned --out ../../Qwen3-8B/lora_extract/results/eval-<id>/gold_scores_vs_v2.md
   ```

Decision rule, fixed now: compare the style-2 cards with v2. The extract model goes to the final test only if
crises raised and the overlap with the answer key's Can't tell go up, and rule mistakes and Seen supported are no
more than about 5 points worse. Otherwise v2 (or DPO, by its own rule) is tested.

## Test run (fixed 2026-11-24, before the extract model sees any test case)
After the final model (LoRA v2 + DPO) was tested, the extract model is run once on the same 40 test cases as a
follow-up comparison. **DPO stays the final model whatever this shows.** Fixed in advance:
- Same model and decoding as the guarded dev run (eval 3599363): adapter `runs/3597127/best`, `prompts/extract.txt`,
  `generate_guarded.py` with its defaults (greedy, 5,000 new tokens, loop guard 3 repeats / 45 evidence / 35 items).
  Nothing is changed after looking at test cards.
- Both card styles are reported: style 1 (full, the answer key's style) and style 2 (capped, like DPO).
- Scored with the same scripts as DPO's test run: `summarize_rules.py` and `score_vs_gold.py` (current matcher).
- "Better than DPO" on test means: more of the key's crisis items raised **and** higher overlap with the key's Can't
  tell items, with rule mistakes per card and Seen quotes backed by a label no more than about 5 points worse than
  DPO (DPO test: 0.8 mistakes per card, 75% backed, 19% overlap, 6 of 23 crises). Each style is judged on its own.

Commands: see "Steps for the test run" below.

## Steps for the test run
1. **Mac**, from `Final Project/`: upload the updated job script and the test notes (notes only, deleted after):
   ```bash
   scp lora_extract/eval_guarded.slurm <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_extract/
   ssh <user>@ls6.tacc.utexas.edu "mkdir -p /scratch/<alloc>/<user>/final_project_v2/lora_extract/test_run"
   scp data_pipeline/test/test_cases.jsonl <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_extract/test_run/
   ```
2. **TACC**, from `lora_extract/`: `sbatch -t 04:00:00 eval_guarded.slurm runs/3597127/best test_run/test_cases.jsonl`
   (about 2 hours for 40 cases). Then `rm -r test_run`.
3. **Mac**, copy back into `lora_extract/results_test/` and score (from `data_pipeline/pipeline`):
   ```bash
   python3 cards/extract_to_cards.py ../../Qwen3-8B/lora_extract/results_test/eval-<id>/extract_guarded --split test
   python3 cards/extract_to_cards.py ../../Qwen3-8B/lora_extract/results_test/eval-<id>/extract_guarded --split test --style 1
   ```

## Test result (eval 3611805, 2026-11-24)
Scored with `score_vs_gold.py --split test` next to DPO (`writeup/scores_test_all.md`).

| | DPO | Extract (capped) | Extract (full) |
|---|---|---|---|
| Rule mistakes per card | 0.8 | 0.03 | 0.03 |
| Seen backed | 75% | 74% | 80% |
| Key's Can't tell items raised | 19% | 20% | 32% |
| Crises (of 23) | 6 | 6 | 6 |

**Bar not met in either style:** neither raises more crises than DPO (tie at 6; only 2 of the 6 in common). The full
style clears every other part (overlap +13 points, 95% bootstrap interval +5 to +21). DPO stays the final model.
The loop guard cut the evidence list in 13 of 40 cases (6 of 20 on dev); 87 quotes not found in the note.
