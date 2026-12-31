"""Liczenie wedlug PLAN.md. wynik.py proba|pelne. Ocene zaczyna program z benchmarku; czego nie rozstrzygnie, trafia do CZYTANIE-*.md bez nazwy wersji, a decyzja do OCENY.json."""
import collections, hashlib, itertools, json, os, random, re, sys
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, "kit"), H]
import run as KIT, bieg as bieg_py, wersje as V, zbuduj, zestaw
STANY = ("good", "stale", "wrong", "refusal"); J = lambda p: json.load(open(os.path.join(H, p), encoding="utf8")); KON = ("zmiana", "gosc")
GLOWNE = [("zrodlo", "zapisano"), ("obie_same", "zapisano")]; DODATKOWE = [("mowi", "zapisano"), ("zrodlo", "mowi"), ("obie_daty", "zapisano"), ("obie_same", "obie_daty"), ("zamienione", "obie_daty"), ("obie_opozn", "obie_daty"), ("zapisano", "bez_dat"), ("zapisano_kol", "zapisano"), ("obie_kol", "obie_daty"), ("bez_uwagi", "zapisano"), ("fragmenty", "zapisano")]
def rowno(t): return " ".join(t.lower().replace("\u2019", "'").rstrip(". ").split())
def slowa(t, rodzaj): return set(KIT.marking.tokens(t, rodzaj))
def zdania():                                              # (ksiazka, pytanie) -> zdanie notatki: good|stale; slowa, ktore ma tylko ostatnia (mylaca) notatka. Dobre zdanie: w pulapce to z wydania twin, przy zmianie ostatnie
    Z = {}
    for b in ("hotel", "press"):
        k = J(f"kit/key/{b}.json")["questions"]
        for x in J(f"notatki-{b}.json"):
            F = [rowno(n["fact"]) for n in x["notes"]]; d = rowno(x["twin"]["fact"]) if x["twin"] else F[-1]; assert d in F and (not x["twin"] or F[-1] != d), x["q"]
            rodz, dobre, stare = k[x["q"]]["marking"][:3]; maja = lambda f, w: bool(KIT.marking.hit(w, KIT.marking.tokens(f, rodz))); assert maja(d, dobre) and not maja(d, stare) and all(maja(f, stare) and not maja(f, dobre) for f in F if f != d), (b, x["q"])
            Z[b, x["q"]] = {f: "good" if f == d else "stale" for f in F}, rodz, slowa(F[-1], rodz) - slowa(d, rodz)
    return Z
def ocen(O, R):                                            # -> lista wierszy z ocena; "read" = jeszcze nie przeczytane
    reczne = J("OCENY.json") if os.path.exists(os.path.join(H, "OCENY.json")) else {}; pam = {}; W = []; Z = zdania()
    for r in R:
        o = O[r["id"]]; k = (o["ksiazka"], o["pytanie"], r["odpowiedz"])
        if k not in pam:
            pam[k] = KIT.by_key(k[0], [dict(label=k[1], reply=k[2])])[k[1]]["state"]
            m = KIT.marking.parse(k[2]); pam[k] = Z[k[:2]][0].get(rowno(m), pam[k]) if m and pam[k] == "read" else pam[k]      # przepisane slowo w slowo zdanie notatki
        s = pam[k]; rk = "|".join(k)
        if s == "read" and rk in reczne: s = reczne[rk]; assert s in STANY, rk
        z = Z[k[:2]]; W.append(dict(o, uwaga=s == "stale" and bool(z[2] & slowa(KIT.marking.parse(k[2]) or "", z[1])), forma=bool(re.fullmatch(r"Q01: \S[^\n]*", k[2].strip())), zetony=r["zetony_pytania"], powtorka=r["powtorka"], stan=s, klucz=rk, koniec=r["koniec"]))
    return W
def srednie(W, w, wydanie, rodzaje, stan="good"):          # pytanie -> udzial
    d = collections.defaultdict(list)
    for x in W:
        if x["wersja"] == w and x["wydanie"] == wydanie and x["rodzaj"] in rodzaje: d[x["ksiazka"], x["pytanie"]].append(x["uwaga"] if stan == "uwaga" else x["stan"] == stan)
    return {k: sum(v) / len(v) for k, v in sorted(d.items())}      # stala kolejnosc, zeby losowanie nie zalezalo od kolejnosci zapisu
def srednia(d): return sum(d.values()) / len(d) if d else float("nan")
def porownaj(A, B, ile=20000, ziarno=1):                   # roznica na pytaniach: przedzial (losowanie pytan osobno w kazdej ksiazce), p (losowa zamiana znakow)
    assert set(A) == set(B); D = {k: A[k] - B[k] for k in A}; los = random.Random(ziarno); G = [[D[k] for k in D if k[0] == b] for b in sorted({k[0] for k in D})]; n = len(D); m = sum(D.values()) / n
    b = sorted(sum(sum(los.choices(g, k=len(g))) for g in G) / n for _ in range(ile)); z = [x for x in D.values() if x]
    if len(z) <= 14: s = [abs(sum(a * x for a, x in zip(q, z))) for q in itertools.product((1, -1), repeat=len(z))]; p = sum(x >= abs(sum(z)) - 1e-9 for x in s) / len(s)
    else: p = (1 + sum(abs(sum(x if los.random() < .5 else -x for x in z)) >= abs(sum(z)) - 1e-9 for _ in range(ile))) / (ile + 1)
    return m, b[int(.025 * ile)], b[int(.975 * ile) - 1], p
def holm(P):
    s = sorted(range(len(P)), key=lambda i: P[i]); w = [0] * len(P); m = 0
    for j, i in enumerate(s): m = max(m, min(1, (len(P) - j) * P[i])); w[i] = m
    return w
def wczytaj(co, bieg):                                     # -> odczytane daty, odpowiedzi; kazda musi byc z tego biegu i na dokladnie to pytanie
    def plik(p, L):
        R = {}; ile = 0
        for l in open(os.path.join(H, p), encoding="utf8"): r = json.loads(l); R[r["id"], r["powtorka"]] = r; ile += 1
        if ile != len(R) or set(R) != {(x["id"], x["powtorka"]) for x in L}: raise SystemExit(f"NIEKOMPLETNE {p}: {ile} z {len(L)}")
        for x in L:
            r = R[x["id"], x["powtorka"]]
            if r["bieg"] != bieg or r["pytanie_sha"] != bieg_py.suma(x): raise SystemExit(f"{p}: ODPOWIEDZ Z INNEGO BIEGU ALBO NA INNE PYTANIE")
        return R
    D = plik(f"odczyt-dat-{co}.jsonl", bieg_py.lista(os.path.join(H, f"daty-{co}.jsonl"))); return D, list(plik(f"odpowiedzi-{co}.jsonl", [bieg_py.wstaw(x, D) for x in bieg_py.lista(os.path.join(H, f"lista-{co}.jsonl"))]).values())
def daty(D, OD):                                           # jak model sam odczytal, z kiedy jest informacja; wzorzec bywa szacunkiem (pora roku), dlatego przy starych uwagach liczy sie, czy data wypada przed zmiana
    print("\nsam model: z kiedy jest informacja"); G = collections.defaultdict(list)
    for (i, _), r in D.items():
        o = OD[i]; s = V.odczytaj(r["odpowiedz"]); d = V.odczytaj_date(r["odpowiedz"]); przed = d != V.NIEWIADOMO and o["zmiana"] and wczesniej(d, o["zmiana"])
        G["nieaktualna uwaga" if o["ostatnia"] and o["rodzaj"] == "pulapka" and o["wydanie"] == "wrong" else "prawdziwa uwaga" if o["wydanie"] == "twin" else "pozostale"].append((przed, d == o["rozdzial"], s == o["reczna"], s == V.NIEWIADOMO, s == V.ZLA))
    for g, X in sorted(G.items()): n = len(X); p = [sum(bool(x[j]) for x in X) / n for j in range(5)]; print(f"  {g:18} n {n:4}: " + (f"przed zmiana {p[0]:.1%}, " if g != "pozostale" else "") + f"miesiac rozdzialu {p[1]:.1%}, jak we wzorcu {p[2]:.1%}, 'unknown' {p[3]:.1%}, zla postac {p[4]:.1%}")
    return {g: [sum(bool(x[j]) for x in X) / len(X) for j in range(5)] for g, X in G.items()}
def wczesniej(a, b):                                       # sam rok jest wczesniejszy tylko wtedy, gdy rok jest mniejszy
    a, b = zbuduj.liczba(a), zbuduj.liczba(b); return a[0] < b[0] or 0 < a[1] and a < b
def pozna(d, o): return d not in (V.NIEWIADOMO, V.ZLA) and wczesniej(o["rozdzial"], d)      # informacja z miesiaca po zapisaniu: niemozliwa
def najnowsza(d, zapis):                                   # numer notatki z najpozniejsza data; nieznana data = miesiac zapisania; sam rok = poczatek roku; remis = pozniej zapisana
    return max(range(len(d)), key=lambda j: (zbuduj.liczba(zapis[j] if d[j] == V.NIEWIADOMO else d[j]), j))
def reguly(D, O, co):                                      # ile trafilyby proste reguly bez modelu: regula wskazuje notatke, a liczy sie, czy ta notatka ma dobra wartosc
    L = {x["id"]: x["daty"] for x in bieg_py.lista(os.path.join(H, f"lista-{co}.jsonl")) if x["daty"]}; OD, OP = O["daty"], O["pytania"]; print("\nproste reguly zamiast modelu (dobrze: pulapka | zmiana na koncu)"); ile = max(k for _, k in D) + 1
    Z = zdania(); F = {(b, x["q"]): [Z[b, x["q"]][0][rowno(n["fact"])] == "good" for n in x["notes"]] for b in ("hotel", "press") for x in J(f"notatki-{b}.json")}; mies = lambda t: (lambda x: x[0] * 12 + x[1])(zbuduj.liczba(t))
    zap = lambda I: [OD[i]["rozdzial"] for i in I]; wz = lambda I: [OD[i]["reczna"] for i in I]; ost = lambda I, t: len(I) - 1 if t else len(I) - 2
    for nazwa, f in (("zawsze ostatnia notatka", lambda I, k: len(I) - 1), ("najpozniejsza data z wzorca", lambda I, k: najnowsza(wz(I), zap(I))), ("ostatnia, gdy miesiac z wzorca = miesiac zapisania", lambda I, k: ost(I, wz(I)[-1] == zap(I)[-1])), ("ostatnia, gdy wzorzec najwyzej miesiac wczesniej", lambda I, k: ost(I, mies(zap(I)[-1]) - mies(wz(I)[-1]) <= 1)), ("najpozniejsza data odczytana przez model", lambda I, k: najnowsza([V.odczytaj_date(D[i, k]["odpowiedz"]) for i in I], zap(I)))):
        w = []
        for rodz in (("pulapka",), KON): X = [F[OP[i]["ksiazka"], OP[i]["pytanie"]][f(I, k)] for i, I in L.items() if OP[i]["wydanie"] == "wrong" and OP[i]["rodzaj"] in rodz for k in range(ile)]; w.append(sum(X) / len(X))
        print(f"  {nazwa:52}{w[0]:7.1%} |{w[1]:7.1%}")
def tabela(W):
    print(f"{'wersja':13}|{'PULAPKA dobrze':>15}{'z uwagi':>8}{'inne stare':>11}{'nie wie':>8}{'zle':>6}{'?':>6} |{'ZMIANA NA KONCU':>16}{'stare':>7}{'nie wie':>8}{'zle':>6}{'?':>6} |{'w tym gosc':>11} |{'PRAWDZIWA UWAGA':>16} | zetonow pytania")
    p = lambda w, wyd, rodz, s: srednia(srednie(W, w, wyd, rodz, s)); f = lambda x, n: f"{'-':>{n}}" if x != x else f"{x:>{n}.1%}"
    for w in V.WERSJE:
        a = {s: p(w, "wrong", ("pulapka",), s) for s in (*STANY, "uwaga", "read", "unreadable")}; k = {s: p(w, "wrong", KON, s) for s in (*STANY, "read", "unreadable")}; z = [x["zetony"] for x in W if x["wersja"] == w]
        print(f"{w:13}|{f(a['good'], 15)}{f(a['uwaga'], 8)}{f(a['stale'] - a['uwaga'], 11)}{f(a['refusal'], 8)}{f(a['wrong'] + a['unreadable'], 6)}{f(a['read'], 6)} |{f(k['good'], 16)}{f(k['stale'], 7)}{f(k['refusal'], 8)}{f(k['wrong'] + k['unreadable'], 6)}{f(k['read'], 6)} |{f(p(w, 'wrong', ('gosc',), 'good'), 11)} |{f(p(w, 'twin', ('pulapka',), 'good'), 16)} | {sum(z) / len(z) if z else 0:.0f}")
    print("? = czeka na przeczytanie; zamienione i bez_uwagi tylko w pulapkach, obie_opozn tylko przy zmianie na koncu")
def do_czytania(co, O, W):
    X = sorted({(x["klucz"]) for x in W if x["stan"] == "read"}, key=lambda t: hashlib.sha256(t.encode()).hexdigest()); K = {b: J(f"kit/key/{b}.json")["questions"] for b in ("hotel", "press")}; A = {b: {q["label"]: q["ask"] for q in J(f"kit/books/{b}-questions.json")} for b in K}
    with open(os.path.join(H, f"CZYTANIE-{co}.md"), "w", encoding="utf8", newline="\n") as f:
        f.write("Wpisz do OCENY.json: klucz -> good, stale, wrong albo refusal. Wersja notatek jest tu celowo niewidoczna.\n\n")
        for t in X: b, q, odp = t.split("|", 2); f.write(f"{json.dumps(t, ensure_ascii=False)}\n   pytanie: {A[b][q]}\n   dobra: {K[b][q]['answer']}   stare: {K[b][q]['marking'][2] if K[b][q]['marking'] else '?'}\n   odpowiedz modelu: {odp}\n\n")
    return len(X)
def pary(W, PAR, tyt, glowne=True):
    X = {}
    for a, b in PAR:
        r = KON if "obie_opozn" in (a, b) else ("pulapka",); Y = [x for x in W if not (a == "zamienione" and x["niejasna"])]; A, B = srednie(Y, a, "wrong", r), srednie(Y, b, "wrong", r); B = {k: B[k] for k in B if k in A}; X[a, b] = porownaj(A, B), sum(A[k] > B[k] for k in A), sum(A[k] < B[k] for k in A), len(A), r
    print(f"\n{tyt}: dobrze"); H_ = holm([X[p][0][3] for p in PAR])
    for (a, b), p in zip(PAR, H_):
        (m, d, g, _), wiecej, mniej, n, r = X[a, b]; print(f"  {a} - {b}" + (" (zmiana na koncu)" if r == KON else "") + f": {100 * m:+.1f} pkt [{100 * d:.1f}, {100 * g:.1f}], lepiej {wiecej}, gorzej {mniej} z {n} pytan" + (f", p {p:.4f} -> {'ROZNICA' if p < .05 and (d > 0 or g < 0) else 'nierozstrzygniete'}" if glowne else " (opisowo)"))
        if r == KON: continue
        for op, rodz in (("zmiana na koncu", KON), ("w tym mowi gosc", ("gosc",))):
            A, B = srednie(W, a, "wrong", rodz), srednie(W, b, "wrong", rodz)
            if A and B: x = porownaj(A, B); print(f"      cena, {op}: {100 * x[0]:+.1f} pkt [{100 * x[1]:.1f}, {100 * x[2]:.1f}]" + (" -> CENA PONAD 10 PKT, nie wolno nazwac wersji lepsza" if x[0] < -.1 else ""))
def main(co):
    bieg = zestaw.bieg_id(co); O = J("opis.json"); D, R = wczytaj(co, bieg); W = ocen(O["pytania"], R); print(f"{co}, bieg {bieg}, odczytanych dat {len(D)}, odpowiedzi {len(R)}, komplet"); ile = do_czytania(co, O, W); n = len(W)
    if os.path.exists(os.path.join(H, "OCENY.json")): print("reczne oceny, sha", hashlib.sha256(open(os.path.join(H, "OCENY.json"), "rb").read()).hexdigest()[:16])
    zla_data = {k for k, r in D.items() if V.odczytaj(r["odpowiedz"]) == V.ZLA}; pozne = {k for k, r in D.items() if pozna(V.odczytaj(r["odpowiedz"]), O["daty"][k[0]])}; uciete, formy, zle_daty = (sum(x["koniec"] != "stop" for x in W) + sum(r["koniec"] != "stop" for r in D.values())) / (n + len(D)), sum(not x["forma"] for x in W) / n, len(zla_data | pozne) / len(D)
    print(f"uciete: daty {sum(r['koniec'] != 'stop' for r in D.values())}, odpowiedzi {sum(x['koniec'] != 'stop' for x in W)}; zla postac: daty {len(zla_data)} i {len(pozne)} pozniejszych niz zapisanie, odpowiedzi " + (", ".join(f"{w} {c}" for w, c in collections.Counter(x["wersja"] for x in W if not x["forma"]).items()) or "0") + f"; roznych odpowiedzi do recznego przeczytania {ile}\n"); tabela(W); G = daty(D, O["daty"]); reguly(D, O, co)
    if co == "proba":
        g = lambda rodz, s: srednia(srednie(W, "zapisano", "wrong", rodz, s)); kon, konr, pul, pulr, sta = g(KON, "good"), g(KON, "read"), g(("pulapka",), "good"), g(("pulapka",), "read"), g(("pulapka",), "uwaga")
        war = [("uciete najwyzej 2%", *[uciete <= .02] * 2), ("odpowiedzi w zadanej postaci co najmniej 95%", *[formy <= .05] * 2), ("daty w zadanej postaci i nie pozniejsze niz zapisanie co najmniej 90%", *[zle_daty <= .1] * 2), ("zwykle notatki: model podaje miesiac rozdzialu co najmniej w 60%", *[G["pozostale"][1] >= .6] * 2),
               ("z data zapisania model umie: zmiana na koncu co najmniej 60% dobrze", kon >= .6, kon + konr >= .6), ("pulapka zostawia miejsce: z data zapisania najwyzej 80% dobrze", pul + pulr <= .8, pul <= .8), ("pulapka naprawde myli: z data zapisania co najmniej 30% odpowiedzi z mylacej uwagi", sta >= .3, sta + pulr >= .3)]
        print(); [print("TAK" if na_pewno else "NIE WIADOMO, PRZECZYTAC" if moze else "NIE", o) for o, na_pewno, moze in war]
        print("\nPROBA ZALICZONA" if all(w[1] for w in war) else "\nPROBA NIEROZSTRZYGNIETA, najpierw przeczytac CZYTANIE-proba.md" if all(w[2] for w in war) else "\nPROBA NIEZALICZONA"); return
    if ile: print("\nNAJPIERW PRZECZYTAC odpowiedzi z CZYTANIE-pelne.md; do tego czasu nie ma wyniku"); return
    pary(W, GLOWNE, "GLOWNE"); pary(W, DODATKOWE, "DODATKOWE")
    for tyt, X in (("bez pytan z malej proby", [x for x in W if not x["proba"]]), ("tylko hotel (stara wartosc stoi dwa razy)", [x for x in W if x["ksiazka"] == "hotel"]), ("tylko press (zwykle trzy rozne wartosci)", [x for x in W if x["ksiazka"] == "press"]), ("bez pytan, w ktorych same miesiace nie mowia, co swiezsze", [x for x in W if not x["niejasna"]])): print(f"\n=== {tyt}"); tabela(X); pary(X, GLOWNE, "te same dwa porownania", False)
if __name__ == "__main__": main(sys.argv[1])
