#!/bin/bash
# odcisk modelu: ustawienia i tokenizer co do bajtu, wagi po wielkosci i dacie
export LC_ALL=C; cd ~/test-a-feasibility/models/Qwen3-4B-Instruct-2507-FP8 && sha256sum *.json merges.txt && stat -c '%n %s %Y' model.safetensors
