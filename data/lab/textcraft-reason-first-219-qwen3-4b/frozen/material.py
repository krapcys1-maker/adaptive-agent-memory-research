"""Miejsca i pytania -> pytania.jsonl: 133 miejsca z "diagnozy" i wszystkie inne przegrane gry z innym odrzuconym poleceniem w tym samym zadaniu"""
import collections as C, json, random, re
from przyczyny import *
_src = open("D:/kordynator/workspace/diagnoza/material.py", encoding="utf8").read().split("Q = []")[0]; exec(_src)   # z_gry() i G, tak samo jak w diagnozie
STARE = [json.loads(l) for l in open("D:/kordynator/workspace/diagnoza/pytania.jsonl", encoding="utf8")]
KROK = {"odrazu": "Do not reason first. Answer at once, in exactly this form:",
        "mysl": "First reason step by step about why the game refused move {nr}. Write this reasoning between <reasoning> and </reasoning>. Then answer in exactly this form:",
        "przepis": "First copy, between <line> and </line>, the one line from the list of crafting commands at the top that makes {ten}. Write nothing else there. Then answer in exactly this form:",
        "inna": "First copy, between <line> and </line>, the one line from the list of crafting commands at the top that makes {inny}. Write nothing else there. Then answer in exactly this form:"}
KONIEC = """
<why>why the game refused move {nr}: one sentence of at most 25 words</why>
<command>the one command that should be entered now instead of move {nr}</command>
If you do not know why, write in <why>: I do not know."""
rzecz = lambda l: re.match(r"craft \d+ (.+?) using ", l)[1]   # nazwa rzeczy tak, jak stoi na liscie
def linia(q):                                              # linia z listy, ktora powstaje rzecz z odrzuconego polecenia, albo None
    z = rozbior(q["unit"], q["polecenie"], q["plecak"])["z"]; return W.recipes[z].command() if z in W.recipes and pokazany(q["unit"], z) else None
def inna(q):                                               # linia bez zwiazku z ruchem: nie ta rzecz, nie jej skladnik, nie cel, nic z polecenia; dlugoscia najblizsza wlasciwej
    d = rozbior(q["unit"], q["polecenie"], q["plecak"]); t = zad(q["unit"]); wl = linia(q); zle = {d["z"], t.target} | set(d["parts"]) | set(d["ma"]) | {i for i, _ in W.recipes[d["z"]].ingredients}
    K = [(abs(len(c) - len(wl)), random.Random(f"inna|{q['miejsce']}|{c}").random(), c, m) for c in t.commands if (m := next(i for i in W.recipes if W.recipes[i].command() == c)) not in zle and not {i for i, _ in W.recipes[m].ingredients} & {d["z"]}]
    return min(K)[2:] if K else None
def buduj():
    ma = C.defaultdict(set); Q = []
    for q in STARE: ma[q["unit"]].add(q["polecenie"].lower()); Q.append({**q, "stare": True})
    for u in sorted(G):
        for x in sorted((x for x in G[u] if isinstance(x, dict)), key=lambda x: x["arm"]):
            if x["polecenie"].lower() not in ma[u]: ma[u].add(x["polecenie"].lower()); Q.append({**x, "stare": False})
    W_ = []
    for q in Q:
        q["miejsce"] = f"{q['unit']}|{q['arm']}|{q['nr']}"; pocz = q["stary"].split(f"\nThe game refused move {q['nr']}. Answer two questions")[0] + f"\nThe game refused move {q['nr']}. "; assert len(pocz) < len(q["stary"])
        l = linia(q); i = inna(q) if l else None; w = {"odrazu", "mysl"} | ({"przepis", "inna"} if i else set())
        W_.append({k: q[k] for k in ("miejsce", "unit", "arm", "nr", "stare", "polecenie", "komunikat", "plecak", "odpowiadaja", "dalsze")} | {"linia": l, "inna": i[0] if i else None, "pytania": {k: pocz + (t + KONIEC).format(nr=q["nr"], inny=i and rzecz(i[0]), ten=l and rzecz(l)) for k, t in KROK.items() if k in w}})
    assert len({q["miejsce"] for q in W_}) == len(W_); return W_
if __name__ == "__main__":
    X = buduj(); open("pytania.jsonl", "w", encoding="utf8", newline="\n").writelines(json.dumps(q, ensure_ascii=False) + "\n" for q in X)
    print("miejsc", len(X), "zadan", len({q["unit"] for q in X}), "nowych", sum(not q["stare"] for q in X), "| z linia", sum(bool(q["linia"]) for q in X), "z inna linia", sum(bool(q["inna"]) for q in X), "| odpowiedzi przy 3 losowaniach", 3 * sum(len(q["pytania"]) for q in X))
    print("bez innej linii:", [q["miejsce"] for q in X if q["linia"] and not q["inna"]], "| dlugosc wlasciwa/inna srednio", [round(sum(len(q[k]) for q in X if q["inna"]) / sum(bool(q["inna"]) for q in X), 1) for k in ("linia", "inna")])
