"""Wynik pelnego badania "kiedy", napisany przed startem. Metoda z dzialu 4 PLAN.md, ta sama co w moc.py, ktora sprawdzalismy czulosc.
uzycie: analiza.py [PLIK]   kod 0 = policzone, 1 = plik niepelny albo z roznych biegow (bez wyniku)"""
import collections, json, os, re, sys
from statistics import NormalDist
import numpy as np
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import zestaw as Z
B, GL = 10000, 1 - .05 / 3
USTAWIENIA = {"model": "Qwen/Qwen3-4B-Instruct-2507-FP8", "temperature": .7, "max_tokens": 2048, "min_tokens": 8, "format_reminder": True}
kuchnia = lambda t: t.split("/")[1].rsplit("-", 1)[1]; sr = lambda x: float(np.mean(x)) if len(x) else float("nan")
def tq(p, v):                                            # kwantyl t, jak w moc.py
    z = NormalDist().inv_cdf(p); return z + (z**3 + z) / (4 * v) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * v**2) + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * v**3)
def przedzial(D, K, poz=GL):                             # D: roznica na gre, K: kuchnia gry -> roznica, dol, gora, ktory przedzial obowiazuje
    D = np.asarray(D, float); u, idx = np.unique(K, return_inverse=True); n, G = len(D), len(u); los = np.random.default_rng(2027); q = [(1 - poz) / 2, (1 + poz) / 2]; d = D.mean()
    a = np.quantile(los.multinomial(n, [1 / n] * n, B) @ D / n, q)
    if G < 2: return d, a[0], a[1], "gry"
    W = los.multinomial(G, [1 / G] * G, B); k = np.quantile((W @ np.bincount(idx, D)) / (W @ np.bincount(idx)), q); k = d + (k - d) * (G / (G - 1)) ** .5 * tq(q[1], G - 1) / NormalDist().inv_cdf(q[1])
    return (d, a[0], a[1], "gry") if a[1] - a[0] >= k[1] - k[0] else (d, k[0], k[1], "kuchnie")
werdykt = lambda lo, hi: "WIECEJ" if lo > 1e-9 else "MNIEJ" if hi < -1e-9 else "NIEROZSTRZYGNIETE"      # koniec przedzialu rowny zeru (co do bledu zaokraglen) to NIEROZSTRZYGNIETE
def stan_u_celu(r):                                      # (przygotowana kiedykolwiek, przygotowana i odlozona u celu, stan przy PIERWSZYM odlozeniu u celu albo None); z odpowiedzi gry
    slowo, rz, cel = re.fullmatch(r"put a (clean|cool|hot) (\w+) in (\w+)", r["cel"].rstrip(".")).groups(); cz = {"clean": "clean", "cool": "cool", "hot": "heat"}[slowo]; po = set(); koniec = False; pierwszy = None
    for o in r["widok"]:
        o = o.lower()
        if (m := re.match(rf"you (clean|cool|heat) the ({rz} \d+) using the ", o)): po = po | {m[2]} if m[1] == cz else po - {m[2]} if {m[1], cz} == {"cool", "heat"} else po
        if (m := re.match(rf"you move the ({rz} \d+) to the {cel} \d+", o)):
            koniec = m[1] in po; pierwszy = (m[1] in po) if pierwszy is None else pierwszy
    return bool(po), koniec, pierwszy
def niepelny(R):
    K = [(r["task"], r["wersja"], r["powt"]) for r in R]; ocz = set(Z.klucze())
    if len(K) != len(ocz) or set(K) != ocz: return f"rozegran {len(K)}, roznych {len(set(K))}, brakuje {len(ocz - set(K))}, obcych {len(set(K) - ocz)}"
    return "gry z roznych biegow" if len({r["bieg"] for r in R}) != 1 else None
def zarzuty(R):
    L = {z["task"]: z for z in Z.lista()}; w = []
    for r in R:
        z = L[r["task"]]; n = r["ruchow"]; pr, ko, _ = stan_u_celu(r)
        for ok, t in ((r["notatki_wyslane"] == z["notatki"][r["wersja"]], "wyslane notatki inne niz na liscie"), (r["cel"].rstrip(".") == z["cel"] and r["rodzaj"] == z["rodzaj"], "inny cel albo rodzaj"), (r["ustawienia"] == USTAWIENIA, "inne ustawienia"), (1 <= n <= 20 and (r["wygrana"] or n == 20), "liczba ruchow"),
                      (len(r["ruchy"]) == len(r["widok"]) == len(r["odpowiedzi"]) == len(r["kroki"]) == n, "dlugosci"), (r["uciete"] == sum(k["koniec"] == "length" for k in r["kroki"]), "liczba ucietych"), (r["zle"] == sum(not k["dozwolony"] for k in r["kroki"]), "liczba niedozwolonych ruchow"),
                      (not r["wygrana"] or pr, "wygrana bez przygotowania rzeczy"), (r["wygrana"] or not ko, "przygotowana rzecz odlozona u celu, a gra nieskonczona"), (len({k["pytanie_sha"] for k in r["kroki"]}) == n, "to samo pytanie dwa razy")):
            if not ok: w.append(f"{t}: {r['task'].split('/')[1]} {r['wersja']} {r['powt']}")
    return w
class Dane:
    def __init__(s, R):
        s.L = {z["task"]: z for z in Z.lista()}; W = collections.defaultdict(list); [W[r["task"], r["wersja"]].append(int(r["wygrana"])) for r in R]; s.S = {k: sr(v) for k, v in W.items()}
        s.G = {r: sorted(t for t, z in s.L.items() if z["rodzaj"] == r) for r in Z.ILE}
    def roznica(s, t, por): return sr([s.S[t, a] - s.S[t, b] for a, b in por])
    def licz(s, rodzaj, por, poz=GL, filtr=None):
        T = [t for t in s.G[rodzaj] if filtr is None or filtr(s.L[t])]
        return (len(T), len({kuchnia(t) for t in T}), *(przedzial([s.roznica(t, por) for t in T], [kuchnia(t) for t in T], poz) if len(T) > 1 else (float("nan"),) * 3 + ("-",)))
P1 = ("mycie", [("clean:kiedy", "clean:obojetny")]); P2 = ("podgrzewanie", [("clean:kiedy", "clean:obojetny"), ("cool:kiedy", "cool:obojetny")]); P3 = ("mycie", [("clean:kiedy", "clean:slowa")])
NAZWY = {1: "(1) PASUJE: \"kiedy\" wobec obojetnego dopisku, mycie", 2: "(2) NIE PASUJE: \"kiedy\" wobec obojetnego dopisku, podgrzewanie, srednia z obu lekcji", 3: "(3) PASUJE: \"kiedy\" wobec slow z zadania, mycie"}
def decyzje(X):                                          # X[i] = (roznica, dol, gora) w punktach; dzial 4 planu, "Co zrobimy z wynikiem"
    w1, w2, w3 = (werdykt(*X[i][1:]) for i in (1, 2, 3))
    if w1 != "WIECEJ": return [f"Krok 1: {w1}. \"Kiedy\" nie zalecamy. Porownania (2) i (3) tylko opisujemy."]
    o = ["Krok 1: WIECEJ. Wniosek dotyczy tylko mycia, bo chlodzenie wypadlo po malej probie.", "Krok 2: " + ("WIECEJ. Dla lekcji, o ktorych wiadomo, ze pasuja: pelne \"kiedy\"." if w3 == "WIECEJ" else f"{w3}. Dla lekcji, o ktorych wiadomo, ze pasuja: slowa z zadania." + (" Nie znaczy to, ze dzialaja tak samo." if w3 == "NIEROZSTRZYGNIETE" else ""))]
    if w2 == "WIECEJ": return o + ["Krok 3: WIECEJ. \"Kiedy\" pomaga takze przy tych dwoch cudzych lekcjach."]
    strata = -X[2][0] if w2 == "MNIEJ" else max(0., -X[2][1]); zysk = X[1][0]
    return o + [f"Krok 3: {w2}. \"Kiedy\" oplaca sie, gdy lekcja pasuje czesciej niz w {100 * strata / (zysk + strata):.0f}% przypadkow ({'strata' if w2 == 'MNIEJ' else 'najgorsza strata z przedzialu'} {strata:.1f}, zysk {zysk:.1f} punktu)."]
def main(plik=None):
    plik = plik or os.path.join(H, Z.WYJSCIE); czyt = lambda p: [json.loads(l) for l in open(p, encoding="utf8")] if os.path.exists(p) else []; R = czyt(plik); bledy, starty = czyt(plik + ".bledy"), czyt(plik + ".starty")
    if (x := niepelny(R)): print("NIEPELNE BADANIE, bez wyniku:", x); return 1
    w = zarzuty(R); D = Dane(R); f = lambda x: f"{100 * x[2]:+.1f} [{100 * x[3]:+.1f}; {100 * x[4]:+.1f}]"
    print(f"PELNE BADANIE \"kiedy\": rozegran {len(R)}, gier {len({r['task'] for r in R})}, bieg {R[0]['bieg']}")
    print(f"bledy programu: {len(bledy)}; gry przerwane i zagrane od nowa: {len(starty) - len(R) - len(bledy)}; zarzuty do zapisu: {len(w)}"); [print("   ", x) for x in [b["blad"] for b in bledy][:5] + w[:10]]
    if w: print("UWAGA: SA ZARZUTY DO ZAPISU. Wyniku nie podawac dalej, zanim nie beda wyjasnione.")
    G = collections.defaultdict(list); [G[r["rodzaj"], r["wersja"]].append(r) for r in R]
    print("\nrodzaj        wersja         rozegran  wygrane     %   uciete  zetonow/gre  niedozw./gre  ruchow  ruchow do wygranej  zlew: poszedl/umyl  lodowka: poszedl/schlodzil  pierwsze odlozenie u celu: gotowe/niegotowe/brak")
    for (a, b), Y in sorted(G.items()):
        n = len(Y); s = lambda k: sum(r[k] for r in Y); idzie = lambda x: sum(any(k["dozwolony"] and k["ruch"].startswith(x) for k in r["kroki"]) for r in Y); O = collections.Counter(stan_u_celu(r)[2] for r in Y)
        print(f"{a:13s} {b:14s} {n:8d} {s('wygrana'):8d} {100 * s('wygrana') / n:5.1f} {s('uciete'):8d} {s('zetony') / n:12.0f} {s('zle') / n:13.2f} {s('ruchow') / n:7.1f} {sr([r['ruchow'] for r in Y if r['wygrana']]):19.1f} {idzie('go to sinkbasin'):13d}/{idzie('clean '):<5d} {idzie('go to fridge'):19d}/{idzie('cool '):<9d} {O[True]:19d}/{O[False]}/{O[None]}")
    print("zlew i lodowka: liczba rozegran, w ktorych choc raz tam poszedl albo umyl/schlodzil cokolwiek. W myciu zlew jest potrzebny, w podgrzewaniu zlew i lodowka sa zbedne. \"Brak\" przy wygranej: w 12 grach kubek jest zapisany naraz na blacie i w ekspresie, wiec wygrana przychodzi zaraz po podgrzaniu.")
    print(f"\nTRZY GLOWNE POROWNANIA, wygrane w punktach, przedzial {100 * GL:.2f}% (razem 95%), szerszy z losowania gier i kuchni"); X = {}
    for i, (rodz, por) in ((1, P1), (2, P2), (3, P3)): x = D.licz(rodz, por); X[i] = tuple(100 * v for v in x[2:5]); print(f"{NAZWY[i]}: {f(x)}  {werdykt(*x[3:5])}   (gier {x[0]}, kuchni {x[1]}, szerszy przedzial: {x[5]})")
    print("\nCO Z TEGO WYNIKA wedlug zasad sprzed startu"); [print("  ", x) for x in decyzje(X)]
    print("\nOPIS, 95%, bez werdyktu"); O95 = lambda n, r, p, fi=None: print(f"   {n}: {f(D.licz(r, p, .95, fi))}  gier {D.licz(r, p, .95, fi)[0]}")
    for s, n in (("clean", "o myciu"), ("cool", "o chlodzeniu")):
        for a, b in (("kiedy", "obojetny"), ("kiedy", "kontrola"), ("obojetny", "kontrola")): O95(f"podgrzewanie, lekcja {n}: {a} - {b}", "podgrzewanie", [(f"{s}:{a}", f"{s}:{b}")])
    for a, b in (("obojetny", "kontrola"), ("kiedy", "kontrola"), ("sama", "kontrola"), ("slowa", "obojetny"), ("kiedy", "sama"), ("obojetny", "sama")): O95(f"mycie: {a} - {b}", "mycie", [(f"clean:{a}", f"clean:{b}")])
    DWA = set(open(os.path.join(H, "dwa-miejsca.txt"), encoding="utf8").read().split()); assert len(DWA) == 12 and DWA <= {t for t in D.G["podgrzewanie"] if D.L[t]["druga_u_celu"]}
    print("\nSPRAWDZENIA, 95%, bez werdyktu"); st = lambda x: "/".join(x)
    for i, (rodz, por) in ((1, P1), (2, P2), (3, P3)):
        DM = DWA if rodz == "podgrzewanie" else set(); print("  " + NAZWY[i].split(":")[0]); O95("bez gier z RULE-V2", rodz, por, lambda z: not z["byla_w_rulev2"]); O95("bez gier z taka sama rzecza u celu", rodz, por, lambda z: not z["druga_u_celu"]); DM and O95("bez 12 gier, w ktorych wystarczy podgrzac", rodz, por, lambda z: z["task"] not in DM); O95("tylko gry niegrane", rodz, por, lambda z: not z["byla_grana"])
        for br in (1, 2, 3): O95(f"brzmienie {br}", rodz, por, lambda z: z["brzmienie"] == br)
        for a, b in por:
            s = a.split(":")[0]
            for g in sorted({st(D.L[t]["dawna_gra"][s]) for t in D.G[rodz]}): O95(f"dawna gra {g}, lekcja {s}", rodz, [(a, b)], lambda z: st(z["dawna_gra"][s]) == g)
        q = [D.licz(rodz, por, GL, lambda z: kuchnia(z["task"]) != k) for k in sorted({kuchnia(t) for t in D.G[rodz]})]; W = collections.Counter(werdykt(*x[3:5]) for x in q); print(f"   bez kazdej kuchni po kolei: roznica od {100 * min(x[2] for x in q):+.1f} do {100 * max(x[2] for x in q):+.1f}, werdykty {dict(W)}")
    return 0
if __name__ == "__main__": sys.exit(main(*sys.argv[1:2]))
