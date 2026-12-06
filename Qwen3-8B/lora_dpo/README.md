# LoRA DPO: prefer the v2 model's better cards

Plan: sample several cards per training window from LoRA v2, score each against that window's training labels
(crises raised, real open items, no invented "same item?" links, no rule mistakes), and train with DPO to prefer
the better card over the worse one. Only training clients are used; dev is for the final comparison and test is
never uploaded.

| Step | Where | Status |
|---|---|---|
| 1. Generate candidates: 6 cards for each of the 173 training windows | TACC, `generate_candidates.slurm` (about 1.5-2.5 h) | **this folder** |
| 2. Score every card against its window's labels; check how many crisis windows have a card that raises the crisis | Mac, `data_pipeline/pipeline/scoring/score_candidates.py` | next |
| 3. Build chosen/rejected pairs | Mac | next |
| 4. DPO training from the v2 adapter (`train_dpo.py`) | TACC | next |
| 5. Dev eval and scoring, against v2, v1 and the baseline | TACC, then Mac | next |

## Step 1: generate candidates
`data/dpo_windows.jsonl` has every 12-note window (stride 6) of the 30 training clients: 173 windows, 113 of them
the v2 training cards (`in_sft`), with the same prompt the LoRA models were trained on
(`data_pipeline/pipeline/cards/dpo_windows.py`). The job loads Qwen3-8B with the v2 adapter merged and samples 6 cards per window
(temperature 0.8, top-p 0.95, up to 1,500 new tokens, Qwen3 non-thinking mode) into
`candidates/v2/candidates.jsonl`, one row per window: `{"case_id", "client", "cards": [6 cards], "n_new_tokens",
"hit_max", "seconds"}`.

1. **Mac**, from `Final Project/`:
   ```bash
   cd lora_dpo && bash tacc_prepare.sh && cd ..
   scp -r tacc_upload_dpo/lora_dpo <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/
   ```
2. **TACC login node** (ends with READY):
   ```bash
   cd /scratch/<alloc>/<user>/final_project_v2/lora_dpo && bash tacc_setup.sh
   ```
3. **Generate**:
   ```bash
   sbatch generate_candidates.slurm            # watch: tail -f logs/cards-dpo-gen-<jobid>.out
   ```
   It prints one line per window. If it stops at the 4-hour limit, submit it again: windows already in
   `candidates/v2/candidates.jsonl` are skipped. To split the work over two GPUs at once:
   `sbatch generate_candidates.slurm --shard 0/2` and `sbatch generate_candidates.slurm --shard 1/2` (each
   writes its own file in `candidates/v2/`; resubmit either if it stops).
4. **Copy back** to the Mac, from `Final Project/`:
   ```bash
   mkdir -p lora_dpo/candidates && scp -r <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/lora_dpo/candidates/v2 lora_dpo/candidates/
   ```

The job samples from `../lora_v2/runs/3590629/best`; set `ADAPTER=...` to use another adapter.

## Steps 2 and 3: score the cards and build pairs (Mac)
From `data_pipeline/pipeline`, after the candidates are copied back:
```bash
python3 scoring/score_candidates.py                            # scores every card; prints Check 1
python3 scoring/score_candidates.py --pairs                    # ... and writes lora_dpo/data/pairs.jsonl
python3 scoring/score_candidates.py --pairs --label-fallback   # if few crisis windows have a good sample (see Check 1)
```
Each card is scored against the labels of its own training window (never dev or test). The reward:

| Part of the card | Reward |
|---|---|
| Raises an open crisis item of the window (Can't tell or question) | +2 each |
| Crisis-sounding line that matches no crisis item (false alarm) | -1 each |
| Can't tell line matching an open item / matching nothing or a closed item | +1 / -1 |
| "Same item?" line matching a labelled unclear link at that note / not matching / pointing at the same or a later note | +1 / -1.5 / -2 |
| "Tries again" line agrees / disagrees with the missed-contact check | +0.5 / -1 |
| Seen quote backed by a label / not; "trying again" with no label for it | +0.5 / -0.5; -1 |
| Question about an open item | +0.5 |
| Hard rule violation; unparseable card | -1 each; -10 |

Crisis words alone ("crisis", "emergency", "safety") never count as raising a crisis: the line has to share a
specific word with the crisis item. Outputs in `candidates/v2/`: `scored.jsonl` (every card, its reward and parts)
and `scored_report.md` (Check 1). Pairs: chosen = the highest-reward card with no hard rule violation, rejected = the
lowest-reward card, kept if the gap is at least 2; at most 12 per client; about 10% of clients held out
(`"split": "heldout"`) to check during DPO training that the preference moves the right way.

**Run on the real candidates** (1,038 cards from job 3594716) with `--pairs --crisis-pairs`: Check 1 passed (in
80 of 91 crisis windows at least one card raises a crisis; the median card raises 52 of the 135 crisis items, the
best card per window 106). 181 pairs: 109 general (chosen: 0 rule violations against 217; 53 bad links against 182)
and 72 crisis (chosen raises 92 crises against 3, similar length); 160 train, 21 held out (clients 26 and 53).

Tested before any real candidates existed, on made-up cards for 29 windows (the card built from the labels, and
broken versions of it): label cards median +6.5 to +7 and best in 29 of 29 windows; invented links -3; crisis words
everywhere -6.5 with no crisis credit; unparseable -10.

## Step 4: DPO training (TACC, about 30-45 min)
`train_dpo.py` starts from the v2 adapter (trainable) and uses the same adapter, frozen, as the reference (its
log-probabilities of every card are computed once at the start). Loss: standard DPO, beta 0.1, plus 0.1 x the
chosen card's mean negative log-likelihood (so good cards don't lose probability along with bad ones). AdamW,
learning rate 1e-5, 10% warmup then cosine decay, 8 pairs per step, 3 epochs (60 steps). Only card tokens are
scored. The 21 held-out pairs (clients never trained on) are scored before training and after each epoch:
preference accuracy (share ranked the right way; 0% before training, when every margin is exactly 0) and DPO loss.
The epoch with the lowest held-out DPO loss is saved to `runs/<job id>/best`.

Tested locally on a tiny random Qwen3 model with the real tokenizer and 16 of the pairs: the card log-probabilities
match a full forward pass exactly; the loss starts at 0.693 (ln 2) and falls; training accuracy goes 0% -> 100% and
held-out accuracy 0% -> 75-100%; all adapters save.

1. **Mac**, from `Final Project/` (the bundle now has `train_dpo.py`, `train_dpo.slurm`, `eval_lora.slurm` and
   `data/pairs.jsonl`; uploading it again leaves `candidates/` on TACC as it is):
   ```bash
   cd lora_dpo && bash tacc_prepare.sh && cd ..
   scp -r tacc_upload_dpo/lora_dpo <user>@ls6.tacc.utexas.edu:/scratch/<alloc>/<user>/final_project_v2/
   ```
2. **TACC**: `cd /scratch/<alloc>/<user>/final_project_v2/lora_dpo && bash tacc_setup.sh` (ends with
   `READY: sbatch train_dpo.slurm`), then `sbatch train_dpo.slurm`.
   Watch: `tail -f logs/cards-dpo-<jobid>.out`. Held-out accuracy should rise above 50% after epoch 1.

## Step 5: dev eval
```bash
sbatch eval_lora.slurm runs/<DPO job id>/best
```
Then copy back `results/eval-<id>` and `runs/<DPO job id>/dpo_log.json`, and score as for v2
(`summarize_rules.py`, `score_vs_gold.py` against v2, v1 and the baseline). Decision rule fixed in advance: use DPO
for the final test only if crises caught go up, false crisis claims don't, and rule mistakes and evidence quality are
no more than about 5 points worse than v2.

## Final choice (fixed 2026-11-20, before any test run)
Dev results (20 cases), DPO (`runs/3596309/best`, eval 3597033) against v2 (eval 3590751): rule mistakes per card
0.4 vs 1.1; Seen supported 82% vs 74%; crises on the answer key's card raised 4 of 12 vs 2; no more false crisis
claims (1 crisis-worded Can't tell line each; 2% of lines on items the key closes, both). Cost: overlap with the
answer key's Can't tell 15% vs 26% (16 of 20 DPO cards have exactly 2 Can't tell items), and "Tries again" lines
right 65% vs 91%. DPO passes the rule fixed in advance. The extract model (lora_extract, with the loop guard, eval
3599363) did not pass its rule in card style 2 (overlap 16%); its style-1 cards scored best on dev (5 of 12 crises,
33% overlap, 0 rule mistakes), but that comparison was chosen after seeing dev results, so it is reported as
exploratory only. **The final test runs the DPO model once**, with the two untuned conditions (and v2) on the same
40 test cases for comparison; nothing is chosen from the test results.

## Test answer key (decided 2026-11-22, after the test cards were generated)
The test key is Claude's labels, made exactly as for dev (Sonnet draft, Opus review, Opus tie-break, sweeps):
`labelling/build_gold.py --split test --claude-key`, cards by `build_train.py --split test` (card style 1).
This keeps dev and test scored the same way. The labels were finished before any test card existed, and the model
choice was already fixed, so the key cannot have been fitted to the results. The human check is done afterwards on
the fixed random sample in `data_pipeline/test/sheets/` (rows drawn before scoring); its error rate is reported next to every
test score. Test scores measure agreement with a Claude-made, sample-audited key, not with human experts.
Results: `lora_dpo/results_test/gold_scores_test.md`.

## Matcher fix (2026-11-24, after test scoring)
`score_vs_gold.py` now ignores generic words ("whether", "still", "what happened", ...) when matching a card line
to an item; two of them used to be enough for a match to an unrelated item. All dev and test runs were rescored
(`writeup/scores_dev_all.md`, `writeup/scores_test_all.md`; old numbers in `*_loose.md` and
`results_test/gold_scores_test_loose.md`; `--loose` restores the old matcher). No decision changes: on dev, DPO still
raises more crises than v2 (3 vs 2) with fewer rule mistakes, and extract style 2 still has lower overlap than v2.
`score_candidates.py` keeps the old matcher so the DPO pairs stay reproducible.
