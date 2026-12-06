# data_pipeline: Standard 6 datasets (train, dev, test)

Everything for the Standard 6–only datasets: labelling, card building, client splits and scoring. It is shared by
both model folders. The model runner, prompts and `rule_checker.py` are in `../Qwen3-8B/baseline/` (and the
`../Qwen3-32B/baseline/` copy); LoRA training on TACC is in `../Qwen3-8B/lora*/` and `../Qwen3-32B/lora*/`.
This folder was called `v2/` during the project (the second version of the data pipeline); it was renamed so it is not
confused with LoRA v2.

## What is here

| Path | What |
|---|---|
| `codebook_standard6.md` | annotation rules v1.0: the full text of Standard 6, six cues, loops with stage and link, what a good card shows |
| `splits.json` | client groups: test 24 clients (40 cases), dev 12 (20 cases), train 73, held out 8. `extension` records the 2026-11-14 growth of dev/test |
| `train/` | `batch1_clients.txt` (the 30 labelled clients), `drafts/A` (Sonnet), `drafts/opus` (Opus review), `merged/`, `reviewed/`, `labels/` (final), `train.jsonl` (for LoRA), `cards_preview.md` |
| `dev/` | `dev_cases.jsonl`, `drafts/{A,opus,adjudicate}`, `merged/`, `reviewed/`, `resolved/`, `gold/` (model labels, no human check), `dev.jsonl` (LoRA validation) |
| `test/` | the same, plus `MANIFEST.json`, which locks the inputs |
| `pipeline/` | the scripts, in groups (next section); `tests/` runs offline |

## Scripts, by group

All scripts are in `pipeline/`. `common.py` (paths, cue names, helpers) and `schema.json` are shared; the prompts the
labelling steps send to Claude are in `pipeline/prompts/`, and the one worked example of labels (client 10) that goes
into those prompts is in `pipeline/prompt_example/`. Run a script from anywhere, for example
`python pipeline/labelling/draft_labels.py --split train ...`.

| Folder | Scripts | What they do |
|---|---|---|
| `labelling/` | `draft_labels`, `merge_drafts`, `auto_checks`, `review_opus`, `adjudicate_opus`, `missed_contact`, `build_gold` | Sonnet draft, automatic checks, Opus review, tie-break, missed contacts, and the dev/test answer key |
| `label_repair/` | `repair_review`, `sweep_opus`, `sweep_check`, `merge_dup_loops`, `sweep_test_split` | Fixes after the first audits: pattern sweeps and the duplicate-loop merge |
| `cards/` | `derive_case`, `render_card`, `check_cards`, `build_train`, `build_extract`, `extract_format`, `extract_to_cards`, `dpo_windows`, `pick_examples` | Labels to cards (training, dev, test), the extract-then-render data and renderer, DPO windows |
| `scoring/` | `score_vs_gold`, `score_candidates` | Content scores against the key; scoring and pairing of DPO candidates |
| `splits/` | `select_splits`, `check_splits`, `make_manifest` | Client splits, the leakage check before every training job, the test-input hashes |
| `tests/` | `test_pipeline`, `test_codebook` | Offline unit tests (need the data present) |

To reproduce the main results you need `labelling/`, `cards/`, `scoring/` and `splits/check_splits.py` and
`splits/make_manifest.py`. `label_repair/` records the fixes made after we audited the first labels.

## How the labels are made

1. **Draft** (`draft_labels.py`): Sonnet 5.5 at medium effort, through the Claude CLI. Training clients are
   labelled once over their whole history, in chunks of 15 notes with context; dev/test are one call per case.
2. **Automatic checks** (`merge_drafts.py`, `auto_checks.py`): exact quotes under 20 words, the template line,
   a retry needs an earlier missed contact, goods provided are not a retry or a loop, no loop in the last note.
   `repair_review.py` fixes or drops the training items that fail.
3. **Opus review** (`review_opus.py`): Opus 5.5 at high effort re-checks every label against the codebook,
   fixes or removes wrong ones, adds missing ones, and gives a reason for each change. Its labels go through the
   same automatic checks. For training this is the last step (`--write-labels` → `train/labels/`).
4. **Tie-breaker** (dev/test, `adjudicate_opus.py`): each disagreement between Sonnet and Opus goes to a fresh
   Opus call as two versions X and Y in random order. A version is used when the codebook clearly settles it;
   otherwise the disagreement stays open, and the Opus review version is kept.
5. **No human check.** We prepared a human check of the test labels (sheets for two annotators) but did not run
   it, and it is not part of this repository. The dev and test answer keys are therefore the Opus-reviewed
   labels (`labelling/build_gold.py`), made by the same model family that drafted them. The labels were checked by
   the automatic rules, the pattern sweeps and our own reading of samples (see the report).
6. **Pattern sweep** (train and dev, `sweep_opus.py`): after the teammate's review of clients 83 and 102, Opus
   looks for the same kinds of error (`sweep_patterns.md`, P2 to P9: unmet requests and referrals with no loop,
   wrong links, double-coded quotes, retries coded as the wrong cue, who-does-what with another party, absences
   used as evidence, crisis responses with no loop) and returns only changes; each one must pass the automatic
   checks. Labels before the sweep are in `train/labels_pre_sweep/` and `dev/gold_pre_sweep/`; changes are in
   `<split>/sweep_log.md`. Round 2 (`--round 2`, P10–P15) and round 3 (`--round 3`, loops only, `sweep_patterns_r3.md`) used errors found by random audits of other clients; `train/human_overrides.json` holds decisions a person made, which win over every round. `sweep_check.py` checks her concrete findings; `train/teammate_comments/sweep_sample.csv`
   is a random sample of changes on other clients for a person.
7. **Missed contacts** (`missed_contact.py`, all splits): one Opus call per client lists the notes where the worker
   tried and failed to reach the client. The cue-3 rule and the "Tries again" line use this instead of the
   `NO_CONTACT` regex, which was wrong both ways on client 83.
8. **Cards** (`build_train.py`): 12-note windows (stride 6) → loop states (`derive_case.py`) → card
   (`render_card.py`), which must pass `rule_checker.py`. Slots are not padded (borderline Seen lines only while
   Seen has fewer than 3; no absences as evidence; open crisis responses first under Can't tell). Neighbour windows
   sharing 3+ Seen lines or the question are dropped, and each client keeps at most 10 cards. `check_cards.py`
   re-checks every Seen quote and reports the line counts.

Note: the same model family drafts, reviews and settles the labels, so test scores measure agreement with a
Claude-made reference, not a human gold standard.

## Commands

Run from `pipeline/`. Arguments such as `../train/...` are relative to that folder.

```bash
cd pipeline
# training (30 clients)
python labelling/draft_labels.py --split train --clients-file ../train/batch1_clients.txt
python labelling/merge_drafts.py --split train --clients-file ../train/batch1_clients.txt
python label_repair/repair_review.py --clients-file ../train/batch1_clients.txt
python labelling/review_opus.py --split train --clients-file ../train/batch1_clients.txt
python labelling/review_opus.py --split train --clients-file ../train/batch1_clients.txt --build --write-labels
python labelling/missed_contact.py --split train      # also --split dev, --split test
python label_repair/sweep_opus.py --split train && python label_repair/sweep_opus.py --split train --apply && python label_repair/sweep_check.py
python label_repair/merge_dup_loops.py --split train && python label_repair/merge_dup_loops.py --split train --apply   # same item opened twice (also --split dev)
python cards/build_train.py                       # train/train.jsonl + cards_preview.md
python splits/check_splits.py ../train/train.jsonl # before every training job

# dev and test (the same for --split dev)
python labelling/draft_labels.py --split test && python labelling/merge_drafts.py --split test
python labelling/review_opus.py --split test && python labelling/review_opus.py --split test --build
python labelling/adjudicate_opus.py --split test && python labelling/adjudicate_opus.py --split test --build
python label_repair/sweep_test_split.py seed     # test labels -> test/labels/, then sweep_opus.py --split test --round 1..3 (+ --apply) and merge_dup_loops.py --split test (+ --apply)
python label_repair/sweep_test_split.py sync     # swept labels -> test/resolved/ (originals in test/resolved_pre_sweep/)
python labelling/build_gold.py --split dev       # dev key = Opus-reviewed labels
python label_repair/sweep_opus.py --split dev && python label_repair/sweep_opus.py --split dev --apply && python cards/build_train.py --split dev
python labelling/build_gold.py --split test --claude-key && python splits/make_manifest.py --note "test gold"

# score model cards against the key (content, not format); writes gold_scores.md/.csv in each run folder
python scoring/score_vs_gold.py ../../Qwen3-8B/lora/results/eval-<id>/tuned ../../Qwen3-8B/lora/results/eval-<id>/base_same_prompt ../../Qwen3-8B/lora/results/eval-<id>/base_v2 --gold-cards-too
```
