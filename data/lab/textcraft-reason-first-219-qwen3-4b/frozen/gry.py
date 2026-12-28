"""Pytania z pytania.jsonl do modelu. Chodzi w WSL, serwer na 127.0.0.1:8001. Kazda odpowiedz ma trzy kroki: A (tylko on rozni wersje), B jedno zdanie wyjasnienia, C polecenie. B i C sa wszedzie takie same.
uzycie: gry.py WYJSCIE LOSOWANIA(np. 1,2,3); losowanie 9 = proba, 6 miejsc x 4 wersje   kody: 0 komplet, 4 STOP, 5 bledy, 8 inny bieg, 9 brak proby"""
import hashlib, json, os, random, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
H = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, H)
from zestaw import bieg_id, publiczny, stoi, suma
MODEL = "Qwen/Qwen3-4B-Instruct-2507-FP8"; URL = "http://127.0.0.1:8001/v1/completions"; WERSJE = ("odrazu", "mysl", "przepis", "inna")
ZNAK = {"mysl": "reasoning", "przepis": "line", "inna": "line"}   # <think> jest dla tego modelu znakiem specjalnym i po nim nie rozumuje (pierwsza proba, 28.12)
LIMIT_A = {"mysl": 1500, "przepis": 80, "inna": 80}; LIMIT_B = 90; LIMIT_C = 60
ziarno = lambda *a: int(hashlib.sha256("|".join(map(str, a)).encode()).hexdigest()[:12], 16) % 2**31
class Stoj(Exception): pass
def ramka(q): return f"<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n"   # to samo, co szablon rozmowy modelu (sprawdzone 28.12)
def pytaj(p, z, ile, stop):                               # -> tekst, zetony, czy skonczyl sie limit, na czym stanal
    b = json.dumps({"model": MODEL, "prompt": p, "temperature": .7, "max_tokens": ile, "seed": z, "stop": stop}).encode(); zle = None
    for k in range(4):
        if stoi(): raise Stoj                              # STOP dziala przed kazdym zapytaniem i kazda powtorka
        try:
            with urllib.request.urlopen(urllib.request.Request(URL, b, {"Content-Type": "application/json"}), timeout=600) as r: j = json.load(r)
            c = j["choices"][0]
            if c["finish_reason"] not in ("stop", "length"): raise RuntimeError("koniec: " + str(c["finish_reason"]))
            return c["text"], j["usage"]["completion_tokens"], c["finish_reason"] == "length", c.get("stop_reason")
        except Exception as e: zle = e; time.sleep(5 * (k + 1))
    raise RuntimeError(f"serwer: {zle!r}"[:200])
def odpowiedz(q, w, l):
    p = ramka(q["pytania"][w]); z = lambda k: ziarno("najpierw-mysl", q["miejsce"], w, l, k); A = sa = None; na = 0; ua = False
    if w != "odrazu":
        t = ZNAK[w]; A, na, ua, sa = pytaj(p + f"<{t}>\n", z("A"), LIMIT_A[w], [f"</{t}>", "<why>"]); A = A.strip(); p += f"<{t}>\n{A}\n</{t}>\n"
    p += "<why>"; B, nb, ub, sb = pytaj(p, z("B"), LIMIT_B, ["</why>", "<command>"]); B = " ".join(B.split())
    p += B + "</why>\n<command>"; C, nc, uc, _ = pytaj(p, z("C"), LIMIT_C, ["</command>"]); C = next((x for x in C.split("\n") if x.strip()), "")
    return {"krokA": A, "zetonyA": na, "limitA": ua, "stanalA": sa, "dlaczego": B, "zetonyB": nb, "limitB": ub, "stanalB": sb, "polecenie": " ".join(C.split()), "limitC": uc}
def main():
    out, los, b = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], bieg_id()
    if los != [9] and (open("PROBA.ok").read().strip() if os.path.exists("PROBA.ok") else "") != b: print("brak dobrej proby dla tego zestawu"); return 9
    if los != [9]:
        try: publiczny()
        except Exception as e: print("PLAN NIE JEST PUBLICZNY:", repr(e)[:300]); return 9
    raw = open(out, "rb").read() if os.path.exists(out) else b""; i = raw.rfind(b"\n") + 1
    if raw[i:]: open(out, "r+b").truncate(i)
    R = [json.loads(x) for x in raw[:i].decode("utf8").splitlines()]
    if any(r["bieg"] != b for r in R): print("ten plik ma odpowiedzi z innego biegu"); return 8
    ma = {(r["miejsce"], r["wersja"], r["los"]) for r in R}; assert len(ma) == len(R)
    Q = [json.loads(x) for x in open("pytania.jsonl", encoding="utf8")]
    if los == [9]: Q = [q for q in Q if q["inna"]][::27][:6]
    J = [(q, w, l) for l in los for q in Q for w in WERSJE if w in q["pytania"] and (q["miejsce"], w, l) not in ma]; random.Random(5).shuffle(J); print("bieg", b, "zrobione", len(ma), "zostalo", len(J), flush=True)
    def pyt(j):
        q, w, l = j
        return None if stoi() else {"miejsce": q["miejsce"], "unit": q["unit"], "wersja": w, "los": l, "bieg": b, "pytanie_sha": suma(q["pytania"][w]), **odpowiedz(q, w, l)}
    bledy = 0
    with ThreadPoolExecutor(16) as P, open(out, "a", encoding="utf8", newline="\n") as f:
        for x in as_completed([P.submit(pyt, j) for j in J]):
            try: r = x.result()
            except Stoj: continue
            except Exception as e: bledy += 1; print("BLAD", repr(e)[:200], flush=True); continue
            if r: f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
    if stoi(): print("STOP"); return 4
    print("koniec, bledow", bledy, flush=True); return 5 if bledy else 0
if __name__ == "__main__": os.chdir(H); sys.exit(main())
