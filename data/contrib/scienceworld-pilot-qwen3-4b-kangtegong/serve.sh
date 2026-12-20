#!/bin/bash
# vLLM server for the #182 ScienceWorld pilot: one RTX 3090 (CUDA_VISIBLE_DEVICES set by the caller).
export VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0
exec python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-4B-Instruct-2507-FP8 \
  --revision 8591804019c8b22094c3b5b4454e0edc05dffc98 --host 127.0.0.1 --port "${PORT:-8011}" \
  --max-model-len 40960 --gpu-memory-utilization 0.85 --enforce-eager --seed 0
