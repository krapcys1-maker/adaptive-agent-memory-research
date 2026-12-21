#!/bin/bash
# vLLM server for the #466 repair pilot: Qwen3-4B FP8 as in the RULE-V2 repeats, one RTX 3090 (CUDA_VISIBLE_DEVICES set by the caller).
export VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0
exec python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-4B-Instruct-2507-FP8 \
  --revision 8591804019c8b22094c3b5b4454e0edc05dffc98 --host 127.0.0.1 --port "${PORT:-8013}" \
  --max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0
