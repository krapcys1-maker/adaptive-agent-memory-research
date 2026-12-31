"""Etap 1: model mowi, na kiedy zdanie bylo prawda (daty-*.jsonl). Etap 2: odpowiada na pytania (lista-*.jsonl). Zapisuje cale odpowiedzi. WSL, model na 127.0.0.1:8001. Nie widzi klucza ani opisu wersji.
kody: 0 komplet, 4 STOP albo NIE, 5 bledy, 8 zapisy z innego biegu, 9 brak zgody"""
import hashlib, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import wersje, zestaw
MODEL = dict(model="Qwen/Qwen3-4B-Instruct-2507-FP8", temperature=.7, max_tokens=200)   # krotka odpowiedz; bez min_tokens, bo "Q01: Friday" ma mniej niz 8 zetonow
FAZA = None                                                # proba albo pelne; te same pytania maja w obu inne ziarna
class Stoj(Exception): pass
def ziarno(x): return int(hashlib.sha256(f"skad-wiadomo-2|{FAZA}|{x['id']}|{x['powtorka']}".encode()).hexdigest()[:12], 16) % 2**31
def pytaj(x):
    d = json.dumps(dict(MODEL, seed=ziarno(x), messages=[dict(role="system", content=x["system"]), dict(role="user", content=x["prompt"])])).encode()
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8001/v1/chat/completions", d, {"Content-Type": "application/json"}), timeout=300) as r: j = json.load(r)
            if j["model"] != MODEL["model"]: raise RuntimeError("odpowiada inny model: " + j["model"])
            c = j["choices"][0]; return dict(odpowiedz=c["message"]["content"] or "", koniec=c["finish_reason"], zetony_pytania=j["usage"]["prompt_tokens"], zetony_odpowiedzi=j["usage"]["completion_tokens"])
        except Exception as e:
            if i == 3: raise
            time.sleep(3 * (i + 1))
def czytaj(plik, bieg):                                    # urwana ostatnia linia jest odcinana i liczona jeszcze raz
    raw = open(plik, "rb").read() if os.path.exists(plik) else b""; i = raw.rfind(b"\n") + 1
    if raw[i:]: open(plik, "r+b").truncate(i)
    R = [json.loads(l) for l in raw[:i].decode("utf8").splitlines()]
    if any(r["bieg"] != bieg for r in R): raise SystemExit(8)
    d = {(r["id"], r["powtorka"]): r for r in R}; assert len(d) == len(R), "powtorzony zapis"; return d
def wstaw(x, D):                                           # w wersji obie_same wpisuje daty, ktore model podal w etapie 1 w tej samej powtorce
    if not x["daty"]: return x
    p = x["prompt"]
    for j, i in enumerate(x["daty"]): assert p.count(f"\u00abD{j}\u00bb") == 1; p = p.replace(f"\u00abD{j}\u00bb", wersje.odczytaj_date(D[i, x["powtorka"]]["odpowiedz"]))
    return dict(x, prompt=p)
def etap(plik, L, bieg, pytaj, naraz):
    ma = czytaj(plik, bieg); J = [x for x in L if (x["id"], x["powtorka"]) not in ma]; print(plik, "do zadania", len(J), flush=True); bledy = stop = 0
    def jedno(x):
        if zestaw.stoi(): raise Stoj
        return dict(bieg=bieg, id=x["id"], powtorka=x["powtorka"], pytanie_sha=suma(x), ziarno=ziarno(x), **pytaj(x))
    with ThreadPoolExecutor(naraz) as P, open(plik, "a", encoding="utf8", newline="\n") as o:
        for f in as_completed([P.submit(jedno, x) for x in J]):
            try: o.write(json.dumps(f.result(), ensure_ascii=False) + "\n"); o.flush()
            except Stoj: stop = 1
            except Exception as e:
                bledy += 1; open(plik + ".bledy", "a", encoding="utf8").write(f"{time.strftime('%d.%m %H:%M:%S')} {e!r}\n"[:400])
                if bledy < 4: print("BLAD", repr(e)[:200], flush=True)
    return 4 if stop or zestaw.stoi() else 5 if bledy else 0
def suma(x): return hashlib.sha256((x["system"] + "\n" + x["prompt"]).encode()).hexdigest()
def lista(plik): return [json.loads(l) for l in open(plik, encoding="utf8")]
def biegnij(co, bieg, pytaj=pytaj, naraz=16):
    global FAZA; FAZA = co
    if (k := etap(f"odczyt-dat-{co}.jsonl", lista(f"daty-{co}.jsonl"), bieg, pytaj, naraz)): return k
    D = czytaj(f"odczyt-dat-{co}.jsonl", bieg); return etap(f"odpowiedzi-{co}.jsonl", [wstaw(x, D) for x in lista(f"lista-{co}.jsonl")], bieg, pytaj, naraz)
if __name__ == "__main__":
    os.chdir(H)
    try: b = zestaw.bieg_id(sys.argv[1])
    except Exception as e: print("BRAK ZGODY:", repr(e)); sys.exit(9)
    k = biegnij(sys.argv[1], b); print("KONIEC kod", k); sys.exit(k)
