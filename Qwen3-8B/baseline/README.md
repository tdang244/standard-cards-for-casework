# Baseline: Standard 6 "card" with Qwen3-8B on TACC

Prompted baseline (no tuning). For each client case (all notes in time order) the model writes a card:
`Looked for / Seen / Can't tell / To talk about`, for NASW Case Management Standard 6.
Qwen3-8B, non-thinking, greedy. Four prompt files in `prompts/`:

| name | what it is |
|---|---|
| `v0_minimal` | role + Standard 6 + four cues + format; no rules, no examples |
| `v1_user_draft` | your prompt, verbatim (baseline of record) |
| `v2_adjusted` | v1 + small edits (quote rule, open-loops first, no assumed outcomes, question rule, spelled-out format) |
| `v3_three_examples` | v2 + Example 3 (client 126, notes 0-3: missed calls, trying again). Only difference from v2 is the extra example |

## Steps

1. **Local:** build the pilot cases (clients 33, 10, 59) from `../synthetic_notes.csv`.
   ```bash
   python make_cases.py
   python run_baseline.py --dry-run     # renders every prompt, no GPU
   ```
2. **Copy to Lonestar6** (code, prompts, pilot cases only; not the full CSV):
   ```bash
   scp -r baseline <user>@ls6.tacc.utexas.edu:/work/<...>/inf385t/
   ```
   (or anywhere under `$WORK`).
3. **Login node, download the model once** (~16 GB, goes to `$WORK/inf385t/hf`):
   ```bash
   cd $WORK/inf385t/baseline
   module load python3/3.9.7
   source $WORK/inf385t/venv/bin/activate
   export HF_HOME=$WORK/inf385t/hf
   python download_model.py
   ```
4. **Smoke test** on an interactive GPU node:
   ```bash
   idev -A <YOUR_TACC_ALLOCATION> -p gpu-a100-small -N 1 -n 1 -t 00:20:00
   source common.sh
   python run_baseline.py --prompts v1_user_draft --limit 1 --local-files-only --output results/smoke
   ```
5. **Real run** (all four prompts, 3 cases = 12 generations):
   ```bash
   sbatch run_baseline.slurm                 # or: sbatch run_baseline.slurm v1_user_draft
   ```
6. **Copy results back:** `scp -r <user>@ls6.tacc.utexas.edu:.../baseline/results .`

## Output
`results/baseline-<jobid>/predictions.jsonl`, one line per (case, prompt): `card` (model text), `raw_output`,
`rendered_input`, token counts, seconds, and `parsed` (sections, Seen lines split into note / quote / item, and flags such as
`sections_ok`, `seen_within_cap`, `one_to_talk_about`, `all_quotes_exact`). The flags are recorded checks, not a score.
`run.json` has versions, GPU, model snapshot hash, and prompt/case file hashes.
Re-running with the same `--output` skips pairs already done.

## Notes
- Pilot clients 33/10/59 are a sanity check; keep them out of later train/test splits. So are the clients whose notes
  are examples in the prompts: 7 and 13 (Examples 1-2) and 126 (Example 3, v3 only).
- Notes are synthetic and de-identified; confirm with your instructor before copying them to TACC.
- Needs transformers >= 4.51 for Qwen3 (the course venv has 4.57.6).
