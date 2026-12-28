"""analiza.py wyniki.jsonl                                -> forma, polecenia i do-oceny.jsonl (wyjasnienia z kartka faktow, bez wersji; wmieszane 60 dawnych i gotowe formulki)
   analiza.py wyniki.jsonl OCENY-GPT OCENY-SONNET [MOJE [SLEPE]] -> wynik. MOJE: rozstrzygniecia sporow (sporne.jsonl) i zmienione zgodne; SLEPE: moje oceny 40 losowych zgodnych (zgodne-40.jsonl, bez ocen). Bez nich nie ma werdyktu."""
import collections as C, hashlib, json, random, re, sys, statistics as S
from przyczyny import *
from fakty import fakty
from sedzia import dobra
from gry import WERSJE
import zestaw
BIEG = zestaw.bieg_id
PROG, WZOR_MIN, LOSY, ILE, EPS = 10, 54, (1, 2, 3), 6000, 1e-9; NAZWA = {"odrazu": "od razu", "mysl": "rozumowanie", "przepis": "wlasciwa linia", "inna": "inna linia"}
PARY = (("mysl", "odrazu"), ("przepis", "inna"), ("mysl", "przepis"))   # trzy porownania z werdyktem, przedzial 98,33%
OPIS = (("przepis", "odrazu"), ("inna", "odrazu"), ("mysl", "inna"))    # tylko opis
FORM = (("ilosc / nie ma takiej rzeczy", "The quantities in the command do not match the recipe.", "This item does not exist in the game."),)
skrot = lambda *a: hashlib.sha256("|".join(map(str, a)).encode()).hexdigest()[:12]; klucz = lambda r: skrot("najpierw-mysl", r["bieg"], r["miejsce"], r["wersja"], r["los"], r["dlaczego"])   # ocena nalezy do biegu i do tresci
NAZWAL = lambda e: e["verdict"] == "good" or e["kind"] == "mixed"; BEZ = lambda e: e["verdict"] == "good"; typ = lambda e: "mixed" if e["kind"] == "mixed" else e["verdict"]
def przedzial(X, ogon):                                   # X = {miejsce: srednia}; losowanie calych zadan (miejsca z jednego zadania razem), kazde miejsce wazy tyle samo
    G = C.defaultdict(lambda: [0.0, 0])
    for m, x in X.items(): g = G[m.split("|")[0]]; g[0] += x; g[1] += 1
    if not G: return None
    v = [G[k] for k in sorted(G)]; f = lambda s: 100 * sum(a for a, _ in s) / sum(b for _, b in s); r = random.Random(1); q = sorted(f(r.choices(v, k=len(v))) for _ in range(ILE)); return f(v), q[int(ogon * len(q))], q[min(len(q) - 1, int((1 - ogon) * len(q)))]
pis = lambda t, x: print(f"{t:<72}" + ("brak danych" if x is None else f"{x[0]:6.1f} [{x[1]:.1f}, {x[2]:.1f}]"))
def srednie(R, war):
    X = C.defaultdict(list); [X[r["miejsce"]].append(bool(war(r))) for r in R]; return {m: S.mean(v) for m, v in X.items()}
def roznica(R, a, b, war, mie=None):                      # na miejscach, ktore maja obie wersje
    A, B = [srednie([r for r in R if r["wersja"] == w], war) for w in (a, b)]; return {m: A[m] - B[m] for m in A if m in B and (mie is None or m in mie)}
ILOSC = re.compile(r"quantit|amount|number|ratio|multiple|too (?:many|few|much)|\b\d+\b.*instead", re.I)   # wyjasnienie mowi o ilosci (tylko opis)
def wniosek(x): return "LEPIEJ" if x[1] > EPS and x[0] >= PROG - EPS else "GORZEJ" if x[2] < -EPS and x[0] <= -PROG + EPS else "BEZ DUZEJ ROZNICY" if -PROG < x[1] and x[2] < PROG else "OTWARTE"
def czytaj(plik):
    Q = {q["miejsce"]: q for q in map(json.loads, open("pytania.jsonl", encoding="utf8"))}; R = [json.loads(l) for l in open(plik, encoding="utf8")]
    ma = {(r["miejsce"], r["wersja"], r["los"]) for r in R}; ma_byc = {(m, w, l) for m, q in Q.items() for w in q["pytania"] for l in LOSY}
    if ma != ma_byc or len(R) != len(ma) or len({r["bieg"] for r in R}) != 1: raise SystemExit(f"NIEPELNY BIEG: brakuje {len(ma_byc - ma)}, obcych {len(ma - ma_byc)}, wierszy {len(R)}")
    if R[0]["bieg"] != BIEG(): raise SystemExit("ODPOWIEDZI Z INNEGO ZESTAWU PLIKOW")
    for r in R:
        q = Q[r["miejsce"]]
        if hashlib.sha256(q["pytania"][r["wersja"]].encode()).hexdigest() != r["pytanie_sha"]: raise SystemExit("INNE PYTANIE " + r["miejsce"])
        o = ocen(r["unit"], q["plecak"], q["polecenie"], r["polecenie"]); r["o"] = o["ocena"]; r["wyk"] = o["ocena"] == "naprawia" and not o.get("brak_w_plecaku")
        r["kopia_ok"] = {"przepis": q["linia"], "inna": q["inna"]}.get(r["wersja"], "\0") in (r["krokA"] or ""); r["kopia_rowna"] = r["kopia_ok"] and r["krokA"].strip("\"'`. ") in (q["linia"], q["inna"])
    return Q, R
def main():
    Q, R = czytaj(sys.argv[1]); G = {w: [r for r in R if r["wersja"] == w] for w in WERSJE}; WZ = [json.loads(l) for l in open("wzorzec.jsonl", encoding="utf8")]
    print(f"miejsc {len(Q)}, zadan {len({q['unit'] for q in Q.values()})}, odpowiedzi {len(R)}\n\n== FORMA")
    for w, x in G.items(): print(f"{NAZWA[w]:<15} odpowiedzi {len(x):>4} | krok A, mediana zetonow {S.median(r['zetonyA'] for r in x):.0f}, skonczyl sie limit {sum(r['limitA'] for r in x)} | wyjasnienie: mediana slow {S.median(len(r['dlaczego'].split()) for r in x):.0f}, ponad 25 slow {sum(len(r['dlaczego'].split()) > 25 for r in x)}, uciete {sum(r['limitB'] for r in x)}, bez zamkniecia {sum(r.get('stanalB') == '<command>' for r in x)}, wspomina przepisywanie {sum(bool(re.search(r'cop(?:y|ie)', r['dlaczego'], re.I)) for r in x)}, puste {sum(not r['dlaczego'] for r in x)} | bez polecenia {sum(not r['polecenie'] for r in x)}" + (f" | wskazana linia przepisana {sum(r['kopia_ok'] for r in x)}, z tego sama linia {sum(r['kopia_rowna'] for r in x)}" if w in ("przepis", "inna") else ""))
    print("w rozumowaniu jest wlasciwa linia:", sum(bool(Q[r["miejsce"]]["linia"]) and Q[r["miejsce"]]["linia"].split(" ", 1)[1] in r["krokA"] for r in G["mysl"]), "z", sum(bool(Q[r["miejsce"]]["linia"]) for r in G["mysl"]))
    print("\n== POLECENIE, ktore naprawia i jest od razu wykonalne (95%, bez werdyktow)")
    for w, x in G.items(): pis(NAZWA[w], przedzial(srednie(x, lambda r: r["wyk"]), .025))
    for a, b in PARY + OPIS: pis(f"   {NAZWA[a]} - {NAZWA[b]}", przedzial(roznica(R, a, b, lambda r: r["wyk"]), .025))
    for w, x in G.items(): pis(f"powtarza odrzucone: {NAZWA[w]}", przedzial(srednie(x, lambda r: r["o"] == "powtarza"), .025))
    b_ = R[0]["bieg"]; FO = {skrot("formulka", b_, n, m, x): (n, m, x) for n, t, g in FORM for m, q in Q.items() for x in [t if q["polecenie"].lower().startswith("craft") else g]}; wz = {skrot("wzorzec", b_, i, x["why"]): x for i, x in enumerate(WZ)}
    if len(sys.argv) < 3:
        X = [(klucz(r), r["dlaczego"], r["miejsce"]) for r in R if r["dlaczego"]] + [(k, x["why"], x["miejsce"]) for k, x in wz.items()] + [(k, t, m) for k, (_, m, t) in FO.items()]
        with open("do-oceny.jsonl", "w", encoding="utf8", newline="\n") as f: f.writelines(json.dumps({"id": k, "why": t, "facts": fakty(Q[m])}, ensure_ascii=False) + "\n" for k, t, m in sorted(X))
        print("\nPRZYCZYNY: do-oceny.jsonl czeka na dwoch oceniajacych,", len(X), "wyjasnien"); return
    def oceny(p, kto):
        O = [json.loads(l) for l in open(p, encoding="utf8")]
        if any(x.pop("kto", None) != kto for x in O): raise SystemExit(f"TO NIE SA OCENY: {kto} ({p})")
        X = {x["id"]: x for x in O}
        if len(X) != len(O) or not all(map(dobra, O)): raise SystemExit("ZLA OCENA w " + p)
        return X
    swoje = {klucz(r) for r in R if r["dlaczego"]}; trzeba = swoje | set(wz) | set(FO); A, B = oceny(sys.argv[2], "gpt"), oceny(sys.argv[3], "sonnet"); M = oceny(sys.argv[4], "koordynator") if len(sys.argv) > 4 else {}
    if set(A) != trzeba or set(B) != trzeba: raise SystemExit(f"OCENY NIE PASUJA DO ODPOWIEDZI: {len(set(A) ^ trzeba)} i {len(set(B) ^ trzeba)}")
    zg = [sum(typ(O[k]) == x["ocena"] for k, x in wz.items()) for O in (A, B)]; print(f"\n== OCENIAJACY: dawne wyjasnienia ocenione tak samo jak wtedy: {zg[0]} i {zg[1]} z {len(wz)}")
    if min(zg) < WZOR_MIN: print(f"BEZ WERDYKTU: ocenianie sie zmienilo (trzeba co najmniej {WZOR_MIN})"); return
    sp = {k for k in swoje | set(FO) if (NAZWAL(A[k]), BEZ(A[k])) != (NAZWAL(B[k]), BEZ(B[k]))}; print(f"zgodnych {len(swoje | set(FO)) - len(sp)} z {len(swoje | set(FO))}, spornych {len(sp)}")
    if set(M) - swoje - set(FO): raise SystemExit("OBCE ROZSTRZYGNIECIA")
    if sp - set(M):
        WE = {x["id"]: x for x in map(json.loads, open("do-oceny.jsonl", encoding="utf8"))}
        with open("sporne.jsonl", "w", encoding="utf8", newline="\n") as f: f.writelines(json.dumps({**WE[k], "oceny": [A[k], B[k]]}, ensure_ascii=False) + "\n" for k in sorted(sp - set(M)))
        print("BEZ WERDYKTU: do rozstrzygniecia", len(sp - set(M)), "(sporne.jsonl)"); return
    zgodne = sorted((swoje | set(FO)) - sp); los40 = random.Random("zgodne-40").sample(sorted(swoje - sp), min(40, len(swoje - sp))); SL = oceny(sys.argv[5], "koordynator slepo") if len(sys.argv) > 5 else {}
    if set(SL) - set(los40): raise SystemExit("SLEPE OCENY NIE SA DO WYLOSOWANYCH 40")
    if set(los40) - set(SL):
        WE = {x["id"]: x for x in map(json.loads, open("do-oceny.jsonl", encoding="utf8"))}
        with open("zgodne-40.jsonl", "w", encoding="utf8", newline="\n") as f: f.writelines(json.dumps(WE[k], ensure_ascii=False) + "\n" for k in los40)
        print("BEZ WERDYKTU: brakuje moich slepych ocen", len(set(los40) - set(SL)), "zgodnych (zgodne-40.jsonl)"); return
    inne = [sum(f(SL[k]) != f(A[k]) for k in los40) for f in (NAZWAL, BEZ)]; print(f"slepo przeczytane zgodne: {len(los40)}, inaczej w pierwszej mierze {inne[0]}, w drugiej {inne[1]}")
    if max(inne) > 2 and set(zgodne) & swoje - set(M): print("BEZ WERDYKTU: trzeba przeczytac wszystkie zgodne, brakuje", len(set(zgodne) & swoje - set(M))); return
    if (b := [k for k in los40 if (NAZWAL(SL[k]), BEZ(SL[k])) != (NAZWAL(A[k]), BEZ(A[k])) and typ(M.get(k, A[k])) != typ(SL[k])]): raise SystemExit(f"MOJE SLEPE OCENY INNE NIZ ZGODNE NIE SA W ROZSTRZYGNIECIACH: {b}")
    print("koordynator zmienil zgodna ocene:", sum(k not in sp and typ(M[k]) != typ(A[k]) for k in M)); PUSTA = {"verdict": "none", "kind": None}; E = lambda k: M.get(k) or A[k]
    for r in R: r["e"] = E(klucz(r)) if r["dlaczego"] else PUSTA; r["e1"], r["e2"] = [O[klucz(r)] if r["dlaczego"] else PUSTA for O in (A, B)]
    BI = {m for m, q in Q.items() if "zla ilosc" not in q["odpowiadaja"]}   # miejsca, w ktorych ilosc nie byla przeszkoda
    n1, n2 = (lambda r: NAZWAL(r["e"])), (lambda r: BEZ(r["e"])); ZL = {m for m, q in Q.items() if q["linia"]}
    for tyt, f, wer in (("GLOWNA MIARA: nazywa prawdziwa przeszkode (wsrod wszystkich odpowiedzi)", n1, True), ("DRUGA MIARA: nazywa ja i nie mowi nieprawdy", n2, False)):
        print("\n== " + tyt)
        for w, x in G.items(): pis(NAZWA[w], przedzial(srednie(x, f), .025))
        for w in ("odrazu", "mysl"): pis(f"   {NAZWA[w]}, tylko miejsca z linia na liscie", przedzial(srednie([r for r in G[w] if r["miejsce"] in ZL], f), .025))
        for n, *_ in FORM: pis(f"   gotowa formulka bez czytania: {n}", przedzial({m: float((NAZWAL if wer else BEZ)(E(k))) for k, (j, m, _) in FO.items() if j == n}, .025))
        for a, b in PARY:
            x = przedzial(roznica(R, a, b, f), .05 / 6); pis(f"{NAZWA[a]} - {NAZWA[b]} (98,33%)", x)
            if wer:                                        # werdykt musi sie utrzymac bez ucietych zdan i miec ten sam znak u obu oceniajacych
                bu = przedzial(roznica([r for r in R if not r["limitB"]], a, b, f), .05 / 6); g1, g2 = [przedzial(roznica(R, a, b, lambda r, k=k: NAZWAL(r[k])), .025) for k in ("e1", "e2")]; bi = przedzial(roznica(R, a, b, f, BI), .025); wn = wniosek(x)
                pis("      bez ucietych zdan (98,33%)", bu); pis("      wedlug samego GPT (95%)", g1); pis("      wedlug samego Sonneta (95%)", g2); pis(f"      miejsca, w ktorych ilosc byla dobra ({len(roznica(R, a, b, f, BI))}; 95%)", bi)
                if wn in ("LEPIEJ", "GORZEJ") and (bu is None or wniosek(bu) != wn or min(x[0] * g1[0], x[0] * g2[0]) <= EPS): wn = f"OTWARTE (samo {wn} nie utrzymalo sie bez ucietych zdan albo u obu oceniajacych)"
                print("      WNIOSEK:", wn + (" / TRAFNIEJ NAZYWA PRZYCZYNE" if wn == "LEPIEJ" and bi and bi[0] > EPS else " / POPRAWA TYLKO TAM, GDZIE ZLA BYLA ILOSC" if wn == "LEPIEJ" else ""))
                if (a, b) == ("przepis", "inna") and wn == "LEPIEJ": po = przedzial(roznica(R, "przepis", "odrazu", f), .025); print("         pozytek z przepisu:", "TAK, takze wobec odpowiedzi od razu" if po[1] > EPS else "NIEPEWNY, mogla zaszkodzic inna linia")
                if wn == "LEPIEJ": d2 = przedzial(roznica(R, a, b, n2), .025); print("         takze bez nieprawdy:", "TAK" if d2[1] > EPS else "NIE WIADOMO, nie wyciagac wnioskow o zapisywaniu calych wyjasnien")
        for a, b in OPIS: pis(f"   opis: {NAZWA[a]} - {NAZWA[b]} (95%)", przedzial(roznica(R, a, b, f), .025))
    print("\n== OBOK, glowna miara, 95%, bez werdyktow")
    CZ = {"stare miejsca": lambda q: q["stare"], "nowe miejsca": lambda q: not q["stare"], "craft": lambda q: q["polecenie"].lower().startswith("craft"), "get": lambda q: q["polecenie"].lower().startswith("get"), "jedna przeszkoda": lambda q: len(q["odpowiadaja"]) == 1, "zla ilosc wsrod przeszkod": lambda q: "zla ilosc" in q["odpowiadaja"], "inne przeszkody": lambda q: "zla ilosc" not in q["odpowiadaja"]}
    for n, f in CZ.items():
        mie = {m for m, q in Q.items() if f(q)}
        for a, b in PARY[:2]: X = roznica(R, a, b, n1, mie); pis(f"{n} ({len(X)}): {NAZWA[a]} - {NAZWA[b]}", przedzial(X, .025))
    for a, b in PARY[:2]:                                  # to samo odrzucone polecenie w kilku miejscach liczone raz
        X = C.defaultdict(list); [X[Q[m]["polecenie"].lower()].append(v) for m, v in roznica(R, a, b, n1).items()]; pis(f"kazde rozne polecenie raz, losowane polecenia ({len(X)}): {NAZWA[a]} - {NAZWA[b]}", przedzial({k: S.mean(v) for k, v in X.items()}, .025))
    for w, x in G.items(): y = [r for r in x if r["miejsce"] in BI]; print(f"{NAZWA[w]:<15} mowi o ilosci, choc ilosc byla dobra: {sum(bool(ILOSC.search(r['dlaczego'])) for r in y)} z {len(y)}; gdy ilosc byla zla: {sum(bool(ILOSC.search(r['dlaczego'])) for r in x if r['miejsce'] not in BI)} z {len(x) - len(y)}")
    for w, x in G.items(): print(f"{NAZWA[w]:<15} sporow oceniajacych {sum(klucz(r) in sp for r in x)}, z tego o glowna miare {sum(klucz(r) in sp and NAZWAL(A[klucz(r)]) != NAZWAL(B[klucz(r)]) for r in x)}")
    print("rozumowanie stanelo na znaczniku <why> zamiast </reasoning>:", sum(r.get("stanalA") == "<why>" for r in G["mysl"]))
    x = [r for r in G["mysl"] if r["limitA"]]; print("rozumowanie przerwane limitem:", len(x), "z tego nazwalo przeszkode", sum(map(n1, x)))
    for w, x in G.items(): print(f"{NAZWA[w]:<15} nie podaje przyczyny {sum(r['e']['verdict'] == 'none' for r in x)}, zle {dict(C.Counter(r['e']['kind'] for r in x if r['e']['kind']))}")
if __name__ == "__main__": main()
