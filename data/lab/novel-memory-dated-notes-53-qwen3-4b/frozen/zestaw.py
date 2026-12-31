"""Zatwierdzony zestaw plikow. Sa DWIE osobne zgody: ZGODA-PROBA i ZGODA-PELNE. Bez pliku zgody nic nie rusza. zestaw.py -> spis; zestaw.py zgoda proba|pelne -> kladzie zgode (tylko po slowie wlasciciela)."""
import hashlib, os, sys
H = os.path.dirname(os.path.abspath(__file__))
sciezka = lambda p: ("/mnt/d/" + p[3:] if os.name != "nt" else p) if p.startswith("D:/") else os.path.join(H, p)
PLIKI = ["PLAN.md", "ZADANIE-NOTATKI.md", "notatki-hotel.json", "notatki-press.json", "wersje.py", "zbuduj.py", "daty-proba.jsonl", "daty-pelne.jsonl", "lista-proba.jsonl", "lista-pelne.jsonl", "opis.json", "bieg.py", "wynik.py", "zestaw.py", "noc.sh", "calosc.sh", "serwer.sh", "model.sh", "MODEL.txt", "kit/run.py", "kit/key/hotel.json", "kit/key/press.json", "kit/parts/marking.py"]
def spis(): return "".join(f"{hashlib.sha256(open(sciezka(p), 'rb').read()).hexdigest()}  {p}\n" for p in PLIKI)
def bieg_id(co):
    z = open(os.path.join(H, {"proba": "ZGODA-PROBA", "pelne": "ZGODA-PELNE"}[co]), encoding="utf8").read()
    if z != co + "\n" + spis(): raise RuntimeError("pliki inne niz w zgodzie")
    if co == "pelne": proba_zaliczona()
    return hashlib.sha256(z.encode()).hexdigest()[:16]
def proba_zaliczona():                                     # odczyt proby musi byc z tego samego zestawu, razem z planem
    z, o = (open(os.path.join(H, p), encoding="utf8").read() for p in ("ZGODA-PROBA", "ODCZYT-PROBY.txt"))
    if "\nPROBA ZALICZONA" not in o or hashlib.sha256(z.encode()).hexdigest()[:16] not in o or z != "proba\n" + spis(): raise RuntimeError("brak zaliczonej proby tym samym zestawem")
def stoi(): return next((x for x in ("NIE", "STOP") if os.path.exists(os.path.join(H, x))), None)
if __name__ == "__main__":
    if sys.argv[1:2] == ["zgoda"]: open(os.path.join(H, {"proba": "ZGODA-PROBA", "pelne": "ZGODA-PELNE"}[sys.argv[2]]), "w", encoding="utf8", newline="\n").write(sys.argv[2] + "\n" + spis()); print(bieg_id(sys.argv[2]))
    elif sys.argv[1:]: print(bieg_id(sys.argv[1]))
    else: print(spis(), end="")
