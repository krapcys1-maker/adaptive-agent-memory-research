"""Proba techniczna (2 zadania x 5 wersji, po 4 ruchy): kazda gra odtworzona od nowa i porownana. sprawdz(R, b) -> lista zarzutow; PROBA.ok kladzie tylko uruchomienie tego pliku, zawsze dla proba.jsonl"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gry; from zestaw import bieg_id, komplet, limit, suma
def odtworz(r, notatka, ruchow):                          # zarzuty do jednej gry: pytania, polecenia, odpowiedzi gry, flagi, dlugosc i wynik
    zle = []; t = gry.zadanie(r["u"]); e = gry.TextCraftEnv(gry.swiat(), t, 50, clear=False); cur, _ = e.reset(); hist = []; koniec = False
    for nr, k in enumerate(r["kroki"], 1):
        if koniec: zle.append("ruchy po koncu gry"); break
        p = gry.tresc(t, hist, cur, notatka)
        if suma(p)[:16] != k["pytanie_sha"] or (notatka is not None) != ("Note from an earlier game" in p) or (notatka and notatka not in p): zle.append("inne pytanie")
        a, znak = gry.parse_action(k["odpowiedz"])
        if (a, znak) != (k["polecenie"], k["znacznik"]): zle.append("inne polecenie niz w odpowiedzi")
        if k["ziarno"] != gry.ziarno(r["u"], r["gra"], nr, k["puste"]): zle.append("inne ziarno")
        if gry.wrong_quantities(gry.swiat(), a, t) != k["zla_ilosc"]: zle.append("inna ocena zlej ilosci")
        hist.append((cur, a)); cur, _, koniec, inf = e.step(a)
        if (cur, inf["valid"]) != (k["gra"], k["przyjete"]): zle.append("inna odpowiedz gry")
    if not koniec and len(r["kroki"]) != ruchow: zle.append(f"gra urwana po {len(r['kroki'])} ruchach")
    if (r["wygrana"], r["krokow"], r["zlych_ilosci"]) != (e.won, len(r["kroki"]), sum(k["zla_ilosc"] for k in r["kroki"])): zle.append("inny wynik albo licznik")
    return [f"{r['u']} {r['wersja']} {r['gra']}: {z}" for z in zle]
def notatki(): return {(z["u"], w): z["notatki"].get(w) for z in map(json.loads, open("zadania.jsonl", encoding="utf8")) for w in gry.WERSJE}
def sprawdz(R, b, plik="proba.jsonl", ruchow=4):
    if (z := komplet(R, plik, b)): return [z]
    N = notatki(); zle = [z for r in R for z in odtworz(r, N[r["u"], r["wersja"]], ruchow)]
    K = [k for r in R for k in r["kroki"]]; bez = sum(not k["znacznik"] for k in K); uc = sum(k["koniec"] == "length" for k in K); ok = sum(k["przyjete"] for k in K)
    # prog z dawnych gier: w LOOP-V1 11-12% z pierwszych 4 ruchow bylo bez polecenia, w probie z notatkami 15-24%, czyli ok. 7 z 40; te same ziarna w 5 wersjach skupiaja je w jednym zadaniu. Ponad 18 = cos zepsute
    if plik == "proba.jsonl" and (bez > 18 or uc > 18 or ok < len(K) / 3): zle.append(f"ruchow {len(K)}, bez znacznika {bez}, uciete {uc}, przyjete {ok}")
    if any(k["zetony"] > limit(b) or k["koniec"] == "length" and k["zetony"] != limit(b) for k in K): zle.append("odpowiedz dluzsza niz limit albo ucieta gdzie indziej")
    return zle
if __name__ == "__main__":
    b = bieg_id(); R = [json.loads(l) for l in open("proba.jsonl", encoding="utf8")]; zle = sprawdz(R, b)
    if zle: print("ZLE:", len(zle), zle[:5]); sys.exit(1)
    open("PROBA.ok", "w").write(b); print("dobra, ruchow", sum(len(r["kroki"]) for r in R))
