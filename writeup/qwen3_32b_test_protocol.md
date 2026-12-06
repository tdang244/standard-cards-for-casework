# Qwen3-32B test-set protocol (written 2026-12-05, before any 32B test run)

- Test inputs: `v2/test/test_cases.jsonl`, SHA-256 `f80beebcb67097ae6eb467d079cd23a4fefcc464b1ed0a911510148f1bae279d`
  (matches `v2/test/MANIFEST.json`; `make_manifest.py --verify` passed on 2026-12-05).
- Models fixed before the test run, chosen on dev or training criteria only, one run each, no retries:
  - LoRA v2 (32B): `lora_v2/runs/1192736/best` (lowest dev loss, epoch 3)
  - Extract-then-render (32B): `lora_extract/runs/1194211/best`, guarded generation
  - LoRA v2 + DPO (32B): `lora_dpo/runs/1195444/best` (epoch with the lowest held-out DPO loss), once trained
  - Prompted baselines: `v2_adjusted` and `lora_v2` prompts, untuned Qwen3-32B
- Same settings as the 8B test run: greedy decoding, no retry, same scorers (`rule_checker.py`, `score_vs_gold.py`).
- Nothing is chosen or changed after seeing test results. The test cases are on Vista only in a one-off `test_run/`
  folder that is deleted afterwards.
- Claim stated before looking: size helps judgment if crises raised (of 23) or the content scores rise beyond the
  8B interval; otherwise size alone does not fix judgment.
