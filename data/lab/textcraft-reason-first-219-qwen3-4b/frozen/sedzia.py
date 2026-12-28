"""Ocenia wyjasnienia porcjami.  uzycie: sedzia.py gpt|sonnet WEJSCIE.jsonl WYJSCIE.jsonl   (wznawia: ocenione id pomija)"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from zestaw import stoi
H = os.path.dirname(os.path.abspath(__file__)); PORCJA = 40; RAZEM = 4; CZAS = 900
POLA = {"id", "verdict", "kind", "all", "sure", "quote"}; RODZAJE = {"false", "mixed", "later", "name_hidden"}
def dobra(x): return isinstance(x, dict) and set(x) == POLA and x["verdict"] in ("good", "bad", "none") and (x["kind"] in RODZAJE if x["verdict"] == "bad" else x["kind"] is None) and type(x["all"]) is bool and type(x["sure"]) is bool
def zapytaj(kto, tekst):
    d = tempfile.mkdtemp(); out = os.path.join(d, "o.txt")
    if kto == "gpt": k = ["codex.cmd", "exec", "--ignore-user-config", "--sandbox", "read-only", "--ephemeral", "--skip-git-repo-check", "--color", "never", "-c", 'approval_policy="never"', "-c", 'web_search="disabled"', "-c", 'model_reasoning_effort="medium"', "-m", "gpt-6.3-astra", "-o", out, "-"]
    else: k = ["claude.cmd", "-p", "--model", "claude-sonnet-5-6", "--output-format", "text", "--tools", "", "--setting-sources", "", "--strict-mcp-config"]
    r = subprocess.run(k, input=tekst, capture_output=True, text=True, encoding="utf8", errors="replace", cwd=d, timeout=CZAS)
    t = open(out, encoding="utf8").read() if kto == "gpt" and os.path.exists(out) else r.stdout or ""
    if not t.strip(): print("pusto:", (r.stderr or "")[-300:], flush=True)
    return t
def porcja(kto, X):
    ma = {}
    for _ in range(3):
        brak = [x for x in X if x["id"] not in ma]
        if not brak or stoi(): break
        try: t = zapytaj(kto, open(os.path.join(H, "SEDZIA.md"), encoding="utf8").read() + "\nInput:\n" + "\n".join(json.dumps(x, ensure_ascii=False) for x in brak) + "\n")
        except Exception as e: print("BLAD", repr(e)[:200], flush=True); continue
        ids = {x["id"] for x in brak}
        for l in t.splitlines():
            try: y = json.loads(l.strip().strip("`"))
            except ValueError: continue
            if dobra(y) and y["id"] in ids: ma.setdefault(y["id"], y)
    return ma
def main():
    kto, we, wy = sys.argv[1:4]; assert kto in ("gpt", "sonnet"); X = [json.loads(l) for l in open(we, encoding="utf8")]; stare = [json.loads(l) for l in open(wy, encoding="utf8")] if os.path.exists(wy) else []; mam = {x["id"] for x in stare}
    if any(x["kto"] != kto for x in stare) or mam - {x["id"] for x in X}: print("w", wy, "sa oceny kogos innego albo innych tekstow"); return 8
    X = [{k: x[k] for k in ("id", "why", "facts")} for x in X if x["id"] not in mam]; P = [X[i:i + PORCJA] for i in range(0, len(X), PORCJA)]; n = 0
    with open(wy, "a", encoding="utf8", newline="\n") as f, ThreadPoolExecutor(RAZEM) as W:
        for m in W.map(lambda p: porcja(kto, p), P): n += len(m); f.writelines(json.dumps({**y, "kto": kto}, ensure_ascii=False) + "\n" for y in m.values()); f.flush()
    print(kto, "ocenione", n, "z", len(X)); return 4 if stoi() else 0 if n == len(X) else 5
if __name__ == "__main__": sys.exit(main())
