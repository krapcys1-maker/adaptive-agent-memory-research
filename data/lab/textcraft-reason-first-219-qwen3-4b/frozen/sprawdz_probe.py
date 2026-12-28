"""Proba: 6 miejsc x 4 wersje (losowanie 9). Sprawdza forme i to, czy krok A naprawde rozni wersje. Nie patrzy na trafnosc."""
import json, sys
import zestaw
from gry import WERSJE, ZNAK
R = [json.loads(l) for l in open(sys.argv[1], encoding="utf8")]; Q = {q["miejsce"]: q for q in map(json.loads, open("pytania.jsonl", encoding="utf8"))}; G = {w: [r for r in R if r["wersja"] == w] for w in WERSJE}
def tylko(r, ta, nie_ta): q = Q[r["miejsce"]]; return q[ta] in r["krokA"] and q[nie_ta] not in r["krokA"] and r["krokA"].count("craft ") == 1   # wskazana linia i zadna inna
W = {"po 6 odpowiedzi": all(len(x) == 6 for x in G.values()), "bieg": {r["bieg"] for r in R} == {zestaw.bieg_id()}, "pytania te same": all(zestaw.suma(Q[r["miejsce"]]["pytania"][r["wersja"]]) == r["pytanie_sha"] for r in R),
     "od razu: bez kroku A": all(r["krokA"] is None for r in G["odrazu"]), "mysl: co najmniej 5 z 6 ponad 200 znakow": sum(len(r["krokA"]) > 200 for r in G["mysl"]) >= 5, "krok A bez obcych znacznikow": all("tool_call" not in (r["krokA"] or "") for r in R), "mysl: limit skonczyl sie najwyzej 2 razy": sum(r["limitA"] for r in G["mysl"]) <= 2,
     "inna: co najmniej 4 z 6 przepisuje wskazana linie": sum(tylko(r, "inna", "linia") for r in G["inna"]) >= 4, "przepis: co najmniej 4 z 6 przepisuje wlasciwa linie": sum(tylko(r, "linia", "inna") for r in G["przepis"]) >= 4,
     "wyjasnienie jest wszedzie": all(r["dlaczego"] for r in R), "zdanie uciete najwyzej raz w kazdej wersji": all(sum(r["limitB"] for r in x) <= 1 for x in G.values()), "serwer podaje, na czym stanal krok A": all(r["limitA"] or r["stanalA"] in ("<why>", f"</{ZNAK[r['wersja']]}>") for r in R if r["wersja"] != "odrazu"), "polecenie jest wszedzie": all(r["polecenie"] for r in R), "polecenia rozne": len({r["polecenie"] for r in R}) > 4}
for k, v in W.items(): print("ok " if v else "ZLE", k)
if not all(W.values()): sys.exit(1)
open("PROBA.ok", "w").write(zestaw.bieg_id())
