# Extract-then-render on Qwen3-32B (Vista)

Same method as `../../Qwen3-8B/lora_extract/`: a separate LoRA adapter trained from the base model on item lists (labels cut
to the window, before cards), a loop guard at generation, and the card written by the same script that wrote the training
cards (`../../data_pipeline/pipeline/cards/render_card.py`). See `../README.md` for what differs. From this folder:

```
bash tacc_prepare.sh                                 # laptop: builds data/{train,dev}.jsonl, writes ../tacc_upload_extract/
python train_lora.py --local-files-only --memory-test   # gh-dev node
sbatch train_lora.slurm                              # -> runs/<job>/best
sbatch eval_guarded.slurm runs/<job>/best [CASES]    # guarded generation -> results/eval-<job>/extract_guarded/
# laptop: MODEL_DIR=Qwen3-32B python ../../data_pipeline/pipeline/cards/extract_to_cards.py <results>/extract_guarded [--split test]
```
