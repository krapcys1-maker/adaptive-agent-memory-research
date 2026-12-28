"""Kladzie ZGODE, gdy pytania ulozone drugi raz sa te same, reszta programu jest taka jak w "diagnozie", a analiza zgadza sie na zmyslonych danych.  uzycie: zgoda.py"""
import json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H); sys.dont_write_bytecode = True; sys.path.insert(0, H)
import zestaw
def koniec(t): print("NIE KLADE ZGODY:", t); sys.exit(1)
if zestaw.stoi(): koniec("jest plik " + zestaw.stoi())
import material
if "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in material.buduj()) != open("pytania.jsonl", encoding="utf8").read(): koniec("pytania ulozone drugi raz sa inne")
pyta = lambda p: open(p, encoding="utf8").read().split("def zapytaj")[1].split("def porcja")[0]
if pyta("sedzia.py") != pyta("../diagnoza/sedzia.py"): koniec("inne pytanie do oceniajacych niz w diagnozie")
for f in ("przyczyny.py", "fakty.py", "SEDZIA.md", "serwer.sh"):
    if open(f, "rb").read() != open("../diagnoza/" + f, "rb").read(): koniec("inny niz w diagnozie: " + f)
r = subprocess.run([sys.executable, "-X", "utf8", "-B", "proba_analizy.py"], capture_output=True).stdout.decode("utf8")
if "WSZYSTKO DOBRZE" not in r: koniec("analiza myli sie na zmyslonych danych")
open("ZGODA.tmp", "w", encoding="utf8", newline="\n").write(zestaw.spis()); os.replace("ZGODA.tmp", "ZGODA"); print("ZGODA", zestaw.bieg_id())
