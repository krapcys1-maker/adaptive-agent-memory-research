"""Jeden zatwierdzony zestaw plikow (ZGODA) dla kontroli limitu, proby technicznej, biegu i analizy.  zestaw.py -> identyfikator albo blad (kod 1); zestaw.py zgoda -> kladzie ZGODE"""
import glob, hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); L = "D:/AAMR/private/lab-textcraft-jasny/"; PR = "D:/kordynator/workspace/nastepna-gra/"
sciezka = lambda p: ("/mnt/d/" + p[3:] if os.name != "nt" else p) if p.startswith("D:/") else os.path.join(H, p)
PLIKI = ["PLAN.md", "NOTATKI.md", "zadania.jsonl", "przyczyny.py", "zrodla.py", "material.py", "zetony.py", "gry.py", "limit.py", "ilosci.py", "analiza.py", "sprawdz_probe.py", "zestaw.py", "calosc.sh", "model.sh", "serwer.sh", "noc.sh", "LIMIT", "MODEL.txt"] + \
        [L + k + "/" + os.path.basename(f) for k in ("textcraft_m5", "experience_memory/experience_memory") for f in sorted(glob.glob(os.path.join(sciezka(L + k), "*.py")))] + [L + "data/pool_manifest.json", PR + "wyniki.jsonl", PR + "zadania.jsonl"]
WERSJE = ("brak", "obojetna", "regula", "prawdziwa", "falszywa")
BIEGI = {"proba.jsonl": [9], "wyniki.jsonl": [1, 2, 3]}   # zgoda wlasciciela 29.12: 76 zadan x 5 wersji x 3 gry; nic innego nie ruszy
wolno_zaczac = lambda: True                               # wlasciciel 29.12 ok. 16:46: karta nie musi byc w dzien wolna; gramy bez przerw, zatrzymuje tylko NIE albo STOP
suma = lambda t: hashlib.sha256(t if isinstance(t, bytes) else t.encode()).hexdigest()
spis = lambda: "".join(f"{suma(open(sciezka(p), 'rb').read())}  {p}\n" for p in PLIKI)
def stoi(): return next((x for x in ("NIE", "STOP") if os.path.exists(os.path.join(H, x))), None)
def klucze(plik):
    U = [json.loads(l)["u"] for l in open(os.path.join(H, "zadania.jsonl"), encoding="utf8")]
    return {(u, w, g) for u in (U[:2] if plik == "proba.jsonl" else U) for w in WERSJE for g in BIEGI[plik]}
def komplet(R, plik, b):                                  # None albo powod
    K = [(r["u"], r["wersja"], r["gra"]) for r in R]; ma = set(K); ocz = klucze(plik)
    if ma != ocz or len(K) != len(ocz): return f"gier {len(K)}, roznych {len(ma)}, brakuje {len(ocz - ma)}, obcych {len(ma - ocz)}"
    return None if {(r["bieg"], r["limit"]) for r in R} == {(b, limit(b))} else "gry z innego biegu albo z innym limitem"
def staly_limit():                                        # plik LIMIT jest czescia ZGODY: "2048" = bez kontroli, "kontrola" = limit.py rozstrzyga miedzy 2048 a 4096
    t = open(os.path.join(H, "LIMIT")).read().strip(); assert t in ("2048", "kontrola"), "zly plik LIMIT"; return 2048 if t == "2048" else None
def limit(b):                                             # limit staly albo wynik kontroli, zapisany raz, zwiazany z ta ZGODA
    if staly_limit(): return 2048
    x = json.load(open(os.path.join(H, "limit.json"), encoding="utf8")); assert x["bieg"] == b and x["limit"] in (2048, 4096), "limit.json nie z tego zestawu"; return x["limit"]
def bieg_id():
    z = open(os.path.join(H, "ZGODA"), "rb").read().decode()
    if z != spis(): raise RuntimeError("pliki inne niz w ZGODZIE: " + ", ".join(a[66:] for a, b in zip(z.splitlines(), spis().splitlines()) if a != b))
    return suma(z)[:16]
if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["zgoda"]: open(os.path.join(H, "ZGODA"), "w", encoding="utf8", newline="\n").write(spis())
        print(bieg_id())
    except Exception as e: print(repr(e)); sys.exit(1)
