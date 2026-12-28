"""Jeden zatwierdzony zestaw plikow (ZGODA) dla proby, biegu i analizy.  zestaw.py -> wypisuje identyfikator albo blad (kod 1)"""
import hashlib, os, re, sys, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
PLIKI = ["PLAN.md", "przyczyny.py", "fakty.py", "sedzia.py", "SEDZIA.md", "pytania.jsonl", "wzorzec.jsonl", "wzorzec.py", "material.py", "gry.py", "analiza.py", "proba_analizy.py", "sprawdz_probe.py", "zestaw.py", "zgoda.py", "calosc.sh", "serwer.sh", "noc.sh"]
sciezka = lambda p: ("/mnt/d/" + p[3:] if os.name != "nt" else p) if p.startswith("D:/") else os.path.join(H, p)
suma = lambda t: hashlib.sha256(t if isinstance(t, bytes) else t.encode()).hexdigest()
spis = lambda: "".join(f"{suma(open(sciezka(p), 'rb').read())}  {p}\n" for p in PLIKI)
def stoi(): return next((x for x in ("NIE", "STOP") if os.path.exists(os.path.join(H, x))), None)
ADRES = "https://raw.githubusercontent.com/krapcys1-maker/adaptive-agent-memory-research/{}/tools/textcraft_syntax/REASON_FIRST_PLAN.md"
def publiczny():                                         # plan z tym identyfikatorem i wszystkimi sumami lezy na GitHubie pod wersja zapisana w PUBLICZNY; inaczej blad
    p = os.path.join(H, "PUBLICZNY"); w = open(p).read().strip() if os.path.exists(p) else ""
    if not re.fullmatch("[0-9a-f]{40}", w): raise RuntimeError("w PUBLICZNY nie ma wersji z GitHuba")
    t = urllib.request.urlopen(ADRES.format(w), timeout=60).read().decode("utf8"); brak = [x for x in [bieg_id()] + spis().splitlines() if x not in t]
    if brak: raise RuntimeError(f"w planie na GitHubie brakuje {len(brak)}: {brak[0]}")
def bieg_id():                                           # identyfikator = suma ZGODY, a ZGODA musi zgadzac sie z plikami
    z = open(os.path.join(H, "ZGODA"), "rb").read().decode()
    if z != spis(): raise RuntimeError("pliki inne niz w ZGODZIE: " + ", ".join(a[66:] for a, b in zip(z.splitlines(), spis().splitlines()) if a != b))
    return suma(z)[:16]
if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["publiczny"]: publiczny()
        print(bieg_id())
    except Exception as e: print(repr(e)); sys.exit(1)
