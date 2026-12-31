#!/bin/bash
# Ustawienia modelu jak w data-czy-usuniecie/serwer.sh. Serwer zyje tak dlugo jak calosc.sh, ktora go wlaczyla: gdy jej nie ma (takze po awarii), osobny sprzatacz po kilkunastu sekundach zamyka cala grupe i zwalnia karte. Zapas na wypadek awarii sprzatacza: 100 godzin.
cd ~/test-a-feasibility; export VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0
# numer grupy = numer tego procesu (exec; timeout zaklada wlasna grupe); sprzatacz rusza grupe tylko wtedy, gdy sa w niej jeszcze procesy vllm
setsid bash -c 'while kill -0 $1 2>/dev/null; do sleep 5; done; sleep 10; pgrep -i -g $2 -f "$3" > /dev/null && kill -9 -- -$2' sprzatacz $PPID $$ "${WZOR_PROBA:-vllm}" < /dev/null > /dev/null 2>&1 &
exec timeout -k 10 360000 nice -n 19 ${SERWER_PROBA:-.venv-vllm/bin/python -m vllm.entrypoints.openai.api_server --model $HOME/test-a-feasibility/models/Qwen3-4B-Instruct-2507-FP8 \
  --served-model-name Qwen/Qwen3-4B-Instruct-2507-FP8 --host 127.0.0.1 --port 8001 --max-model-len 16384 --gpu-memory-utilization 0.72 --enforce-eager --seed 0}
