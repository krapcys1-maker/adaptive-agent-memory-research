"""Ile jest par i jakie: zrodlo (zla ilosc, potem dobre polecenie na te sama rzecz) i zadanie docelowe. Bez modelu."""
import sys, json, collections as C
sys.dont_write_bytecode = True; sys.path.insert(0, "D:/kordynator/workspace/nastepna-gra-pelne")
from przyczyny import *
from przyczyny import _CRAFT
PP = [json.loads(l) for l in open("D:/kordynator/workspace/audyt-jasny-wynik-2026-12-17/material/loop_v1_zapisane.jsonl", encoding="utf8")]
def dobre_dla(liczby, r):                                 # czy polecenie o tych liczbach (ile, posortowane skladniki) przeszloby dla przepisu r
    n, s = liczby; k, reszta = divmod(n, r.count); return reszta == 0 and k > 0 and sorted(s) == sorted(x * k for _, x in r.ingredients)
def liczby(a): m = _CRAFT.match(a); return int(m[1]), [n for n, _ in czesci(m[3])[0]]
Z, CEL = [], C.defaultdict(lambda: {"arm": {}, "rzeczy": C.Counter()})
for p in PP:
    if p["arm"] not in ("none", "placebo"): continue
    u = p["unit"]; e = gra(u); zle = {}; dobre = set(); ile = C.Counter()
    for i, a in enumerate(p["actions"], 1):
        a = czysty(a or "None"); inv = dict(e.inventory); o, _, _, inf = e.step(a); x = rzecz(a); d = rozbior(u, a, inv)
        if d["typ"] == "craft" and inf["valid"]:
            if x in zle and x not in dobre:               # pierwsze dobre polecenie po bledzie; przed bledem dobrego nie bylo
                z = zle[x]; Z.append({"u": u, "arm": p["arm"], "rzecz": x, **z, "dobre": a, "krok_dobre": i, "przepis": W.recipes[x].command(), "ile_zlych": ile[x]})
            dobre.add(x)
        elif d["typ"] == "craft" and d["p"] == ["zla ilosc"] and pokazany(u, x):
            ile[x] += 1; m = _CRAFT.match(a); parts = dict((i2, n) for n, i2 in czesci(m[3])[0])
            if all(inv.get(k, 0) >= n for k, n in parts.items()):   # wszystkie skladniki w tej liczbie byly w plecaku: "brak skladnika" jest na pewno falszem
                if x not in zle: zle[x] = {"zle": a, "krok_zle": i, "odp": o, "plecak": inv}
    CEL[u]["arm"][p["arm"]] = {"ok": p["solved"], "zle": sum(ile.values())}
    if not p["solved"]: CEL[u]["rzeczy"] += ile
cele = {u: c for u, c in CEL.items() if any(not a["ok"] and a["zle"] >= 3 for a in c["arm"].values())}
def pasuje(z, u):
    if z["u"] == u: return "to samo zadanie"
    A, B = set(zad(u).commands), set(zad(z["u"]).commands)
    drzewo = {zad(u).target} | set(W.closure(zad(u).target))
    if z["rzecz"] in drzewo or z["przepis"] in A: return "ta sama rzecz"
    if A & B: return "wspolny przepis"
    if any(dobre_dla(liczby(z["dobre"]), W.recipes[i]) for i in drzewo if i in W.recipes): return "przepisane liczby wystarcza"
    return None
def zle_pasuje(z, u):                                     # liczby ze ZLEGO polecenia przypadkiem dobre dla czegos potrzebnego w nowym zadaniu (uwaga GPT M2)
    return any(dobre_dla(liczby(z["zle"]), W.recipes[i]) for i in {zad(u).target} | set(W.closure(zad(u).target)) if i in W.recipes)
if __name__ == "__main__":
    print("zrodel", len(Z), "zadan", len({z["u"] for z in Z}), "rzeczy", len({z["rzecz"] for z in Z}), "| celow", len(cele))
    pow_ = C.Counter(pasuje(z, u) for u in cele for z in Z); print(pow_)
    ma = {u: sum(pasuje(z, u) is None for z in Z) for u in cele}; print("celow z choc jednym zrodlem", sum(v > 0 for v in ma.values()), sorted(ma.values()))
    for z in Z: print(z["u"][10:], "|", z["krok_zle"], z["zle"], "=>", z["krok_dobre"], z["dobre"], "| przepis", z["przepis"][6:], "|", z["ile_zlych"])
