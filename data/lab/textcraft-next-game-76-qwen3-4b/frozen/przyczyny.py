"""Prawdziwe przyczyny odmowy w TextCraft, najmniejsza droga do celu i ocena polecenia zaproponowanego przez model. Bez modelu."""
import json, re, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, "D:/AAMR/private/lab-textcraft-jasny")
from textcraft_m5.env import TextCraftEnv, make_task, _GET, _CRAFT, _PART
from textcraft_m5.recipes import World, load_recipes
W = World(load_recipes(Path("D:/AAMR/private/dane-zewnetrzne-2026-11-15/textcraft-1.16.5")))
RZECZY = set(W.raw) | set(W.recipes)
_T = {}
def zad(u): return _T.setdefault(u, make_task(W, u.split("/", 1)[1].replace("_", " ")))
def czysty(a): return " ".join(str(a).split())
def zapis(x): return " ".join(re.sub(r"(?i)minecraft:", "", x).replace("_", " ").lower().split())
def liczba(x):                                            # ta sama nazwa w liczbie pojedynczej albo mnogiej
    k = [x + "s", x + "es"] + ([x[:-1]] if x.endswith("s") else []) + ([x[:-2]] if x.endswith("es") else [])
    return [y for y in k if y in RZECZY]
def pokazany(u, i): return i in W.recipes and W.recipes[i].command() in zad(u).commands
def gra(u, inv=None, jasna=False):
    e = TextCraftEnv(W, zad(u), 10**6, jasna); e.reset(); e.inventory.update(inv or {}); return e

def _wez(u, it, n):
    p = []; z = zapis(it)
    if z != it: p.append("zapis nazwy")
    if z not in RZECZY and liczba(z): p.append("liczba nazwy"); z = next((y for y in liczba(z) if y in W.raw), liczba(z)[0])
    if z in W.recipes: p.append("trzeba zrobic")
    elif z not in W.raw: p.append("nie istnieje")
    if n < 1: p.append("zla ilosc")
    return p, z
def czesci(t):                                            # skladniki; "3 cobblestone and 3 quartz" bez przecinka to dwa skladniki i zly zapis polecenia
    X = []; zly = False
    for k in t.split(","):
        m = _PART.match(k.strip())
        if m and zapis(m[2]) not in RZECZY and re.search(r" (?:and|&) \d+ ", m[2]): zly = True; X += re.split(r" (?:and|&) (?=\d+ )", k.strip())
        else: X.append(k.strip())
    M = [_PART.match(x) for x in X]; return [(int(m[1]), m[2].lower()) for m in M if m], zly or not all(M)
def rozbior(u, a, inv):
    """Wszystko, co wiadomo o odrzuconym poleceniu. p: kazda z tych przeszkod sama wystarczy do odmowy; dal: wyjda dopiero po ich usunieciu; nazwy: {jak napisano: jak trzeba}"""
    a = czysty(a); g, c = _GET.match(a), _CRAFT.match(a); d = {"typ": "get" if g else "craft" if c else None, "p": [], "dal": [], "z": None, "nazwy": {}, "poz_nazwy": {}, "parts": {}, "ma": {}, "obce": [], "brakuje": [], "K": {1}, "n": 0, "out": 0, "literalnie": []}
    p, dal = d["p"], d["dal"]
    if g:
        it = g[2].lower(); d["n"] = int(g[1]); d["literalnie"] = [it]
        if zapis(it) not in RZECZY and re.search(r"(,| and | & )\s*\d* ?\w", it):
            p.append("dwie rzeczy naraz")
            for x in [re.sub(r"^\d+ ", "", x.strip()) for x in re.split(r",| and | & ", it) if x.strip()]:
                q, z = _wez(u, x, 1); dal += [y for y in q if y not in dal]; d["literalnie"].append(x)
                if z != x and z in RZECZY: d["poz_nazwy"][x] = z
            return d
        q, z = _wez(u, it, d["n"]); p += q; d["z"] = z
        if z != it and z in RZECZY: d["nazwy"][it] = z
        return d
    if not c: p.append("zapis polecenia" if re.match(r"(?i)(get|craft|inventory)\b", a) else "brak polecenia"); return d
    n, out = int(c[1]), c[2].lower(); z = zapis(out); d["n"] = n; X, zly = czesci(c[3]); d["literalnie"] = [out] + [x for _, x in X]
    if zly: p.append("zapis polecenia")
    if z != out: p.append("zapis nazwy")
    if z not in RZECZY and any(y in W.recipes for y in liczba(z)): p.append("liczba nazwy"); z = next(y for y in liczba(z) if y in W.recipes)
    if z != out and z in RZECZY: d["nazwy"][out] = z
    d["z"] = z; parts = d["parts"]; r = W.recipes.get(z); ma = d["ma"] = dict(r.ingredients) if r else {}
    for ile, x in X:
        i = zapis(x)
        if i != x and "zapis nazwy" not in p: p.append("zapis nazwy")
        if i not in RZECZY and liczba(i):
            i = next((y for y in liczba(i) if y in ma), liczba(i)[0])
            if "liczba nazwy" not in p: p.append("liczba nazwy")
        if i != x and i in RZECZY: d["nazwy"][x] = i
        parts[i] = parts.get(i, 0) + ile
    if not r: p.append("to sie bierze" if z in W.raw else "nie ma takiego przepisu"); return d
    obce, brakuje = d["obce"], d["brakuje"]; obce += [i for i in parts if i not in ma]; brakuje += [i for i in ma if i not in parts]; por = {i: x for i, x in parts.items() if i in ma}; d["out"] = r.count
    if len(obce) == len(brakuje) == 1: por[brakuje[0]] = parts[obce[0]]        # zamiana jednego skladnika: ilosc porownujemy z tym, ktory ma tam byc
    d["por"] = por
    if obce or brakuje: p.append("zle skladniki")
    k = n // r.count; d["K"] |= {x // y for x, y in [(n, r.count)] + [(por[i], ma[i]) for i in por] if x >= y and x % y == 0}
    if n < 1 or n % r.count or any(x != ma[i] * k for i, x in por.items()): p.append("zla ilosc")
    k = d["k"] = k if k and not n % r.count else 1
    if any(inv.get(i, 0) < x * k for i, x in ma.items()): (dal if p else p).append("brak w plecaku")
    return d
def przyczyny(u, a, inv): d = rozbior(u, a, inv); return d["p"], d["dal"]

def droga(u, inv):                                        # (ile polecen najmniej, ile sztuk brakuje), (0, 0) = cel w plecaku
    cel = zad(u).target; trzeba = {cel: 1}; polecen = sztuk = 0
    while trzeba:
        i = max(trzeba, key=lambda x: (W.depth.get(x, 0), x)); b = trzeba.pop(i) - inv.get(i, 0)
        if b <= 0: continue
        polecen += 1; sztuk += b
        if i in W.recipes:
            r = W.recipes[i]; k = -(-b // r.count)
            for x, y in r.ingredients: trzeba[x] = trzeba.get(x, 0) + y * k
    return polecen, sztuk
def plan(u, inv):                                         # nastepne polecenie na najkrotszej drodze (tylko do proby)
    trzeba = {zad(u).target: 1}; ost = None
    while trzeba:
        i = max(trzeba, key=lambda x: (W.depth.get(x, 0), x)); b = trzeba.pop(i) - inv.get(i, 0)
        if b <= 0: continue
        if i in W.recipes:
            r = W.recipes[i]; k = -(-b // r.count); ost = r.command(k)
            for x, y in r.ingredients: trzeba[x] = trzeba.get(x, 0) + y * k
        else: ost = f"get {b} {i}"
    return ost

def rzecz(a):                                             # czego dotyczy polecenie, po poprawieniu zapisu
    a = czysty(a); m = _GET.match(a) or _CRAFT.match(a)
    if not m: return None
    z = zapis(m[2]); return z if z in RZECZY else (liczba(z) or [z])[0]
def ocen(u, inv, odrzucone, nowe):
    """naprawia = to samo wytworzone albo wziete, juz dobrze zapisane; omija = inne polecenie, ktore skraca droge; nic = przyjete, drogi nie skraca; powtarza; odrzucone"""
    nowe = czysty(nowe or "").strip("'\"`. "); e = gra(u, inv); przed = droga(u, inv)
    if not nowe or nowe.lower() == "none": return {"ocena": "brak"}
    A, B = rozbior(u, odrzucone, inv), rozbior(u, nowe, inv); lit = lambda d: sorted(d["literalnie"])
    if nowe.lower() == czysty(odrzucone).lower() or A["typ"] == B["typ"] == "craft" and (A["n"], A["z"], A["parts"], lit(A), A["p"]) == (B["n"], B["z"], B["parts"], lit(B), B["p"]): return {"ocena": "powtarza"}
    o, *_, info = e.step(nowe); ok = info["valid"]; skraca = ok and droga(u, e.inventory) < przed; c = _CRAFT.match(nowe); w = {"przyjete": ok, "skraca": skraca, "odpowiedz_gry": o}
    stare, p = A["p"], B["p"]; ta_sama = rzecz(nowe) == rzecz(odrzucone) or (A["typ"] == B["typ"] == "craft" and A["z"] not in RZECZY and set(A["parts"]) == set(B["ma"])) \
        or (stare == ["dwie rzeczy naraz"] and B["typ"] == "get" and any(B["z"] == zapis(x) or B["z"] in liczba(zapis(x)) for x in A["literalnie"][1:]))      # poprawiona nazwa wyrobu; jedna z rzeczy wymienionych razem
    if stare == ["brak w plecaku"]:                       # naprawa = zmniejsza brak skladnikow tego samego przepisu
        k = max(1, A["n"] // A["out"]); brak = lambda I: sum(max(0, x * k - I.get(i, 0)) for i, x in A["ma"].items()); napr = ok and brak(e.inventory) < brak(inv)
        return {**w, "ocena": "naprawia" if napr or ok and skraca and ta_sama else "omija" if ok and skraca else "nic" if ok else "odrzucone", "brak_w_plecaku": False}
    if c and ta_sama and p in ([], ["brak w plecaku"]): return {**w, "ocena": "naprawia", "brak_w_plecaku": p != []}
    if ok and skraca: return {**w, "ocena": "naprawia" if ta_sama else "omija", "brak_w_plecaku": False}
    return {**w, "ocena": "nic" if ok else "odrzucone"}
