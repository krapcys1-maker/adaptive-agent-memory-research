"""Wynik pelnego badania, tylko z kompletu 1140 gier. Reguly z PLANU, zapisane przed pierwsza gra.  uzycie: analiza.py (czyta wyniki.jsonl)"""
import collections as C, json, math, random, statistics as S, sys
from zestaw import WERSJE
import ilosci
GLOWNA = ("prawdziwa", "obojetna"); DRUGIE = [("prawdziwa", "regula", "wygrana"), ("prawdziwa", "falszywa", "wygrana"), ("prawdziwa", "regula", "zle"), ("prawdziwa", "falszywa", "zle")]
ODCZYT = [("regula", "obojetna", "wygrana"), ("falszywa", "obojetna", "wygrana")]; LOS = 20000
def t_kryt(df, p=.975):                                   # kwantyl rozkladu t bez scipy: bisekcja po calce
    f = lambda x: math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)
    def F(x, n=2000): h = x / n; return .5 + h / 3 * (f(0) + f(x) + sum((4 if i % 2 else 2) * f(i * h) for i in range(1, n)))
    a, b = 0, 20
    for _ in range(60): m = (a + b) / 2; a, b = (m, b) if F(m) < p else (a, m)
    return a
def roznice(R, a, b, miara):                              # jedna CALKOWITA liczba na zadanie: suma z 3 gier jednej wersji minus suma drugiej; przez 3 dzielimy dopiero na koncu, zeby zero bylo zerem
    G = C.defaultdict(list); [G[r["u"], r["wersja"]].append(r[miara]) for r in R]; return {u: sum(G[u, a]) - sum(G[u, b]) for u in sorted({r["u"] for r in R})}
def test(D, grupy=None):                                  # srednia, przedzial 95% (t po zadaniach), p z losowej zamiany znakow
    x = list(D.values()); n = len(x); m = S.fmean(x); e = S.stdev(x) / math.sqrt(n) * t_kryt(n - 1); rn = random.Random(76)
    ile = sum(abs(sum(v if rn.random() < .5 else -v for v in x)) >= abs(sum(x)) - 1e-9 for _ in range(LOS)); w = {"r": m / 3, "od": (m - e) / 3, "do": (m + e) / 3, "p": (ile + 1) / (LOS + 1), "za": sum(v > 0 for v in x), "przeciw": sum(v < 0 for v in x)}
    if grupy:                                             # to samo, gdy losujemy cale grupy zadan (wspolne zrodlo notatki)
        Q = C.defaultdict(list); [Q[grupy[u]].append(v) for u, v in D.items()]; Q = list(Q.values()); B = sorted(sum(q) / len(q) / 3 for q in ([v for g in (rn.choice(Q) for _ in Q) for v in g] for _ in range(4000))); w["grupami"] = (B[100], B[3899])
    return w
def holm(P):                                              # poprawione p w kolejnosci wejscia
    k = sorted(range(len(P)), key=lambda i: P[i]); o = [0] * len(P); m = 0
    for j, i in enumerate(k): m = max(m, min(1, (len(P) - j) * P[i])); o[i] = m
    return o
def licz(R, Z):
    R = [{**{k: v for k, v in r.items() if k != "kroki"}, "wygrana": int(r["wygrana"]), **ilosci.policz(r), "uciete": sum(k["koniec"] == "length" for k in r["kroki"])} for r in R]
    G = C.Counter((r["u"], r["wersja"]) for r in R); assert set(G.values()) == {3} and len(G) == 76 * 5, "niepelny bieg"
    zr = {z["u"]: z["zrodlo"]["rzecz"] for z in Z}; o = {"wersje": {}, "glowna": test(roznice(R, *GLOWNA, "wygrana"), zr)}
    for w in WERSJE: X = [r for r in R if r["wersja"] == w]; o["wersje"][w] = {"wygrane": sum(r["wygrana"] for r in X), "z": len(X), "zle": S.fmean(r["zle"] for r in X), "proby": sum(r["proby"] for r in X), "zle_razem": sum(r["zle"] for r in X), "bez_prob": sum(r["proby"] == 0 for r in X), "pierwsze": sum(r["pierwsze"] for r in X), "pierwsze_dobre": sum(r["pierwsze_dobre"] for r in X), "krokow": S.fmean(r["krokow"] for r in X), "uciete": sum(r["uciete"] for r in X), "ruchow": sum(r["krokow"] for r in X)}
    for nazwa, L in (("drugie", DRUGIE), ("odczyt", ODCZYT)):
        T = [test(roznice(R, a, b, m), zr) for a, b, m in L]; H = holm([t["p"] for t in T]); o[nazwa] = {f"{a} - {b}, {m}": {**t, "p_holm": h} for (a, b, m), t, h in zip(L, T, H)}
    o["opis"] = {f"{a} - brak": test(roznice(R, a, "brak", "wygrana")) for a in WERSJE[1:]}
    TE = {z["u"] for z in Z if z["zrodlo"]["zle"].split(" using ")[1] == z["zrodlo"]["dobre"].split(" using ")[1]}
    o["czesci"] = {n: {w: (sum(r["wygrana"] for r in R if r["wersja"] == w and f(r["u"])), sum(r["wersja"] == w and f(r["u"]) for r in R)) for w in WERSJE} for n, f in (("te same skladniki, inna liczba wyrobu", lambda u: u in TE), ("pozostale", lambda u: u not in TE))}
    N8 = {Z[i - 1]["u"] for i in (6, 7, 13, 17, 39, 60, 64, 68)}; o["bez8"] = test({u: v for u, v in roznice(R, *GLOWNA, "wygrana").items() if u not in N8})
    o["zdania"], o["decyzja"] = odczyt(o["glowna"], o["drugie"], o["odczyt"]); return o
def strona(t): return 0 if t["p_holm"] >= .05 else 1 if t["r"] > 0 and t["grupami"][0] > 0 else -1 if t["r"] < 0 and t["grupami"][1] < 0 else 0
def odczyt(g, d, q):                                      # jedna tabela: z tych samych pieciu stron (1 lepiej, -1 gorzej, 0 nie pokazane) powstaja zdania i decyzja
    G = 1 if g["od"] > 0 and g["grupami"][0] > 0 else -1 if g["do"] < 0 and g["grupami"][1] < 0 else 0; pr = d["prawdziwa - regula, wygrana"]
    PR, PF = strona(pr), strona(d["prawdziwa - falszywa, wygrana"]); RO, FO = strona(q["regula - obojetna, wygrana"]), strona(q["falszywa - obojetna, wygrana"]); blisko = -.1 < pr["od"] and pr["do"] < .1
    z = ["GLOWNE: zdanie z prawdziwa przyczyna " + {1: "daje wiecej wygranych niz obojetne", -1: "daje mniej wygranych niz obojetne", 0: "nie pokazalo przewagi nad obojetnym"}[G]]
    if G and g["p"] >= .05: z.append("UWAGA: losowa zamiana znakow daje p co najmniej 0,05; wynik glowny zalezy od metody")
    if not G and (g["od"] > 0 or g["do"] < 0): z.append("UWAGA: sam zwykly przedzial omija zero, ale po losowaniu calych zrodel juz nie; piszemy „nie pokazane”")
    z.append("Falszywe zdanie " + {1: "tez daje wiecej wygranych niz obojetne" if G == 1 else "daje wiecej wygranych niz obojetne", -1: "szkodzi wzgledem obojetnego", 0: "nie rozni sie w sposob pokazany od obojetnego; to nie dowod, ze jest bezpieczne"}[FO])
    z.append("Prawdziwe a falszywe zdanie: " + {1: "prawdziwe daje wiecej wygranych", -1: "falszywe daje wiecej wygranych", 0: "nie pokazano roznicy"}[PF])
    if G == 1 and FO == 1: z.append("Razem: zdanie o bledzie pomaga, a prawdziwe pomaga bardziej" if PF == 1 else "Razem: pomaga zdanie o ilosciach, nie pokazalismy, ze musi byc prawdziwe")
    z.append("Zdanie z przyczyna a sama regula: " + ({1: "zdanie z przyczyna daje wiecej wygranych", -1: "sama regula daje wiecej wygranych"}.get(PR) or ("nie pokazano roznicy, caly przedzial w granicach 10 pkt" if blisko else "nie rozstrzygniete")) + (", ale roznica jest mniejsza niz 10 pkt" if PR and blisko else ""))
    z.append("Sama regula " + {1: "daje wiecej wygranych niz obojetne zdanie", -1: "daje mniej wygranych niz obojetne zdanie", 0: "nie pokazala przewagi nad obojetnym zdaniem"}[RO])
    if G == 1 and PR == 1: k = "zapisujemy zdanie z przyczyna; nastepne pytanie: czy pomaga przyczyna zapisana przez samego agenta"
    elif RO == 1 and (PR == -1 or G != 1 or blisko): k = "wystarczy krotka regula"
    elif G == 1 and PR == -1: k = "sama regula wypadla lepiej niz zdanie z przyczyna, ale jej przewagi nad obojetnym nie pokazano; bez zmiany zalecen"
    elif G == 1: k = "zdanie z przyczyna pomaga, ale nie wiemy, czy lepiej niz regula; bez zmiany zalecen"
    elif FO == 1: k = "pomoglo tylko zdanie falszywe; bez zalecen, najpierw czytamy gry"
    else: k = "nic nie pokazalo przewagi nad obojetnym zdaniem; konczymy ten kierunek dla tego modelu"
    return z, k + ("; przyczyne wolno zapisac dopiero, gdy potwierdzi ja gra" if FO == -1 else "")
def przerwane(R, S):                                      # starty bez zapisanej gry, w kazdej wersji
    s = C.Counter(x["wersja"] for x in S); r = C.Counter(x["wersja"] for x in R); return {w: s[w] - r[w] for w in WERSJE}
P = lambda p: "ponizej 0.0001" if p < .0001 else f"{p:.4f}"
def raport(R, Z, S=()):
    o = licz(R, Z); print("PELNE BADANIE „nastepna gra”: 76 zadan x 5 wersji x 3 gry\n"); f = lambda t, m: f"{t['r'] * m:+.1f} [{t['od'] * m:.1f}; {t['do'] * m:.1f}], p {P(t['p'])}" + (f", po poprawce {P(t['p_holm'])}" if "p_holm" in t else "") + f"; zadan z roznica dodatnia/ujemna {t['za']}/{t['przeciw']}" + (f"; losujac zrodla [{t['grupami'][0] * m:.1f}; {t['grupami'][1] * m:.1f}]" if "grupami" in t else "")
    for w, v in o["wersje"].items(): print(f"{w:10} wygrane {v['wygrane']}/{v['z']} ({100 * v['wygrane'] / v['z']:.1f}%), zlych ilosci {v['zle']:.1f} na gre ({v['zle_razem']} z {v['proby']} polecen z dobrymi skladnikami; gier bez takiego polecenia {v['bez_prob']}), dobre ilosci juz w pierwszej probie z dobrymi skladnikami {v['pierwsze_dobre']}/{v['pierwsze']}, krokow {v['krokow']:.1f}, uciete {v['uciete']}/{v['ruchow']} ({100 * v['uciete'] / v['ruchow']:.1f}%)")
    print("\nGLOWNE, wygrane w pkt, prawdziwa - obojetna:", f(o["glowna"], 100))
    for n in ("drugie", "odczyt"): print(f"\n{n.upper()} (poprawka Holma w tej grupie):"); [print(" ", k, f(t, 100 if "wygrana" in k else 1), "| POKAZANE" if strona(t) else "") for k, t in o[n].items()]
    print("\nOPIS, bez poprawki:"); print("  prawdziwa - obojetna bez 8 zadan z dodatkowym brakiem skladnikow", f(o["bez8"], 100)); [print(" ", k, f(t, 100)) for k, t in o["opis"].items()]; [print(" ", n, {w: f"{a}/{b}" for w, (a, b) in v.items()}) for n, v in o["czesci"].items()]; S and print("\nGry przerwane i zagrane od nowa, w kazdej wersji:", przerwane(R, S)); print("\nODCZYT WEDLUG PLANU:"); [print(" -", x) for x in o["zdania"]]; print("\nCO ROBIMY:", o["decyzja"])
if __name__ == "__main__":
    import sprawdz_probe; from zestaw import bieg_id
    R = [json.loads(l) for l in open("wyniki.jsonl", encoding="utf8")]; zle = sprawdz_probe.sprawdz(R, bieg_id(), "wyniki.jsonl", 50)      # najpierw wszystkie 1140 gier odtworzone od nowa
    if zle: print("ZLE:", len(zle), zle[:5]); sys.exit(1)
    raport(R, [json.loads(l) for l in open("zadania.jsonl", encoding="utf8")], [json.loads(l) for l in open("wyniki.jsonl.starty", encoding="utf8")])
