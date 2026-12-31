"""Czy cztery notatki kazdego zadania maja tyle samo zetonow modelu. WSL, .venv-vllm. Bez karty."""
import json, os; from tokenizers import Tokenizer
T = Tokenizer.from_file(os.path.expanduser("~/test-a-feasibility/models/Qwen3-4B-Instruct-2507-FP8/tokenizer.json")); n = lambda s: len(T.encode(s).ids)
Z = [json.loads(l) for l in open("zadania.jsonl", encoding="utf8")]; zle = [(z["u"], {w: n(t) for w, t in z["notatki"].items()}) for z in Z if len({n("\n" + t + "\n") for t in z["notatki"].values()}) != 1]
print("zadan", len(Z), "nierownych", len(zle), zle[:2], "zakres", min(n(z["notatki"]["regula"]) for z in Z), max(n(z["notatki"]["regula"]) for z in Z)); raise SystemExit(bool(zle))
