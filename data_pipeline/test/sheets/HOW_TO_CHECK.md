# How to check the test sheets

Each of you has two sheets: `test_notes_<you>.csv` (one row per note, cue columns) and `test_loops_<you>.csv`
(one row per open item and per later mention). Labels follow `data_pipeline/codebook_standard6.md`.

The labels were made by three model passes. Sonnet 5.5 drafted them. Opus 5.5 reviewed them. Where the two
disagreed, a fresh Opus call settled it when the codebook clearly decides. Every quote has been checked against
its note word for word. **You only check the rows marked in the `check` column.** These rows were picked at random,
so they also measure how accurate the rows nobody checks are.

| check | What it means | What to do |
|---|---|---|
| `yes` | The models could not settle this row. `why_check` shows both versions and the tie-breaker's reason. | Read the note, fix the labels, set `reviewed` = yes |
| `sample` | The models agreed or settled this row. It was picked at random. | Check it just as carefully, fix it if needed, set `reviewed` = yes |
| (empty) | Not part of the check. | Nothing to do |

- `why_check` reports what the models did, but **they are not always right**. Go by the codebook.
- For a loop, the `check` value is on its `open` row and applies to its `event` rows too.
- A few deliberate errors are hidden in `yes` and `sample` rows to measure how carefully rows are checked.
  Do not open `test/keys/`.
- Cases 54, 56, 78 and 108 are blank on A2's sheet (every row says `yes`). A2: label them from the notes
  alone, without looking at A1's sheet. A1 checks the pre-filled version as usual. This is the only place
  where a person labels from scratch, so it shows how far the pipeline is from a person.
- About 60-70 rows each. When you finish, run `python3 check_sheets.py --split test --annotator <you>` in
  `data_pipeline/pipeline` until it prints OK.
