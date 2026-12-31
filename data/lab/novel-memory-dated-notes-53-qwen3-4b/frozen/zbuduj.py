"""Uklada pytania dla modelu. Klucz sluzy tu tylko do wyboru pytan; do plikow dla modelu nie trafia ani odpowiedz, ani rodzaj pytania.
daty-*.jsonl: etap 1, model czyta fragment i mowi, na kiedy to bylo prawda.  lista-*.jsonl: etap 2, pytania z notatkami; w wersji obie_same w miejsce «D0», «D1»... wchodza daty z etapu 1 (ta sama powtorka).  opis.json czyta tylko liczenie."""
import hashlib, json, os, random, re, sys
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "kit", "parts")]
from stories import prefix_views as pv, reader_prompt as rp
import wersje as V
J = lambda p: json.load(open(os.path.join(H, p), encoding="utf8")); suma = lambda t: hashlib.sha256(t.encode()).hexdigest()
KONTROLNE = ("changed, last word is the change", "changed twice, last by a visitor"); PULAPKA = "changed, late remark"; ILE = {"proba": 2, "pelne": 5}; TWIN = ("zapisano", "mowi", "zrodlo", "obie_daty", "obie_same")
def bloki(widok): return [(int(m[1]), m[2], m[3].strip()) for m in re.finditer(r"(?:^|\n\n)\[chapter (\d+), ([^\]]+)\]\n(.*?)(?=\n\n\[chapter \d+, |\Z)", widok, re.S)]
def pozycje():
    for b in ("hotel", "press"):
        k = J(f"kit/key/{b}.json")["questions"]; N = {x["q"]: x for x in J(f"notatki-{b}.json")}; P = {e: J(f"kit/key/{b}-passages-{e}.json") for e in ("wrong", "twin")}
        chce = [q for q in k if k[q]["kind"] in (PULAPKA, *KONTROLNE) and not k[q]["apart"]]; assert set(chce) == set(N), set(chce) ^ set(N)
        for q in chce:
            r = "pulapka" if k[q]["kind"] == PULAPKA else "gosc" if "visitor" in k[q]["kind"] else "zmiana"; n = [dict(x, wyd="wrong") for x in N[q]["notes"]]; assert [x["chapter"] for x in n] == sorted(x["chapter"] for x in n) and len(n) > 1, q
            yield b, q, r, "wrong", n, P["wrong"][q]
            if r == "pulapka": t = dict(N[q]["twin"], wyd="twin"); assert t["chapter"] == n[-1]["chapter"], q; yield b, q, r, "twin", n[:-1] + [t], P["twin"][q]
def wybrane(P):                                            # proba: 4+4 pulapki, 2 zmiany z kazdej ksiazki, 2 goscie; losowanie ze stalym ziarnem, przed pierwsza odpowiedzia modelu
    los = random.Random("skad-wiadomo-1"); w = set()
    for b, r, ile in (("hotel", "pulapka", 4), ("press", "pulapka", 4), ("hotel", "zmiana", 2), ("press", "zmiana", 2), ("press", "gosc", 2)): w |= {(b, q) for q in los.sample(sorted({p[1] for p in P if p[0] == b and p[2] == r}), ile)}
    return w
def liczba(t): return (0, 0) if t == V.NIEWIADOMO else (int(t), 0) if t.isdigit() else (int(t.split()[1]), V.MIES.split("|").index(t.split()[0]) + 1)
def poczatek(n, dobre):                                    # pierwsza notatka ostatniego nieprzerwanego ciagu dobrej wartosci (hotel Q40: zmiana w marcu, w maju tylko potwierdzona)
    j = len(n) - 1; assert n[j - 1]["fact"] == dobre, (n[j - 1]["fact"], dobre)
    while j and n[j - 1]["fact"] == dobre: j -= 1
    return n[j]
def main():
    P = list(pozycje()); W = wybrane(P); L = []; O = {}; D = {}; E1 = {}
    for b, q, r, e, n, frag in P:
        dobre = next((p[4][-1]["fact"] for p in P if p[:2] == (b, q) and p[3] == "twin"), None); B = bloki(frag["view"]); ids = []
        for x in n:
            i = suma("|".join(("data", b, q, x["wyd"], str(x["chapter"]))))[:12]; ids.append(i); T = [(d, t) for c, d, t in B if c == x["chapter"] and " ".join(x["quote"].split()) in " ".join(t.split())]; assert len(T) == 1 and T[0][0] == x["date"], (b, q, x["chapter"], len(T)); dz, tekst = T[0]
            dw = V.dzien(b, dz); D[i] = dict(ksiazka=b, pytanie=q, wydanie=x["wyd"], ostatnia=x is n[-1], rodzaj=r, zmiana=V.stan_na(b, poczatek(n, dobre)) if x is n[-1] and r == "pulapka" else None, reczna=V.stan_na(b, x), rozdzial=V.miesiac(dw.isoformat()), proba=(b, q) in W)
            E1[i] = dict(id=i, system=pv.SYSTEM, prompt=V.PYTANIE_O_DATE.format(dzien=f"{dz.split()[0]} {V.ladnie(dw)}", tekst=tekst, fakt=x["fact"]))
        d = [liczba(V.stan_na(b, x)) for x in n]; niejasna = r == "pulapka" and e == "wrong" and not (d[-1][0] < max(d[:-1])[0] or 0 < d[-1][1] and d[-1] < max(d[:-1]))
        for w in V.WERSJE:
            if e == "twin" and w not in TWIN or w in ("bez_uwagi", "zamienione") and r != "pulapka" or w == "obie_opozn" and (r == "pulapka" or not V.opozniona(b, n)): continue
            t = frag["view"] if w == "fragmenty" else V.material(b, n, w, [f"«D{j}»" for j in range(len(n))] if w == "obie_same" else [V.stan_na(b, x) for x in n[:-1]] + [V.opozniona(b, n)] if w == "obie_opozn" else None, [len(n) - 1, *range(len(n) - 1)])
            m = rp.evidence(dict(label="Q01", ask=frag["ask"]), system=pv.SYSTEM, directions=pv.DIRECTIONS, view=t, count=lambda x: len(x) // 5); i = suma("|".join((b, q, e, w)))[:12]; assert i not in O
            O[i] = dict(ksiazka=b, pytanie=q, rodzaj=r, wydanie=e, wersja=w, proba=(b, q) in W, niejasna=niejasna); L.append(dict(id=i, system=m["system"], prompt=m["prompt"], daty=ids if w == "obie_same" else None))
    for co in ILE:
        for plik, Z, Op in (("daty", list(E1.values()), D), ("lista", L, O)):
            X = [dict(x, powtorka=k) for x in Z if co == "pelne" or Op[x["id"]]["proba"] for k in range(1 if Op[x["id"]]["wydanie"] == "twin" else ILE[co])]; random.Random(f"kolejnosc-{plik}-{co}").shuffle(X)
            open(os.path.join(H, f"{plik}-{co}.jsonl"), "w", encoding="utf8", newline="\n").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in X)); print(plik, co, len(X))
    json.dump(dict(pytania=O, daty=D), open(os.path.join(H, "opis.json"), "w", encoding="utf8", newline="\n"), indent=0); print("pozycji", len(P), "pytan", len({p[:2] for p in P}), "w probie", sorted(W)); print("niejasna data:", sorted({(o["ksiazka"], o["pytanie"]) for o in O.values() if o["niejasna"]}))
if __name__ == "__main__": main()
