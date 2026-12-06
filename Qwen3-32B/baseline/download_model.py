#!/usr/bin/env python3
"""Download Qwen3-32B to the Hugging Face cache on the login node, before using a GPU.

Run with HF_HOME set (see README), e.g. HF_HOME=$WORK/inf385t/hf python download_model.py
"""

from __future__ import annotations

import argparse

from huggingface_hub import snapshot_download

from run_baseline import MODEL_ID

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--revision", default=None)
    args = ap.parse_args()
    path = snapshot_download(repo_id=args.model, revision=args.revision,
                             allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt", "*.jinja"])
    print(path)
