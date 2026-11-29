#!/usr/bin/env bash
set -euo pipefail
CUDA_VISIBLE_DEVICES="" .venv/bin/python eval.py --source data/record_20250620_190324.mp4 --config config.json --out out_demo --baseline baseline/190324.json
