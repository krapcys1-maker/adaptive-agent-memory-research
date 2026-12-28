#!/bin/bash
# ustawienia jak w data-czy-usuniecie/serwer.sh, tylko najnizszy priorytet
cd ~/test-a-feasibility; export VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0
exec nice -n 19 .venv-vllm/bin/python -m vllm.entrypoints.openai.api_server --model ~/test-a-feasibility/models/Qwen3-4B-Instruct-2507-FP8 \
  --served-model-name Qwen/Qwen3-4B-Instruct-2507-FP8 --host 127.0.0.1 --port 8001 --max-model-len 16384 --gpu-memory-utilization 0.72 --enforce-eager --seed 0
