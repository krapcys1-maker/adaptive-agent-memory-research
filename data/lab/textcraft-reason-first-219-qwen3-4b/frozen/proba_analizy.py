"""Analiza i zadawanie pytan na zmyslonych danych o znanym wyniku. Przypadki ida w 4 procesach."""
import contextlib, hashlib, io, json, os, random, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
sys.dont_write_bytecode = True
import analiza as A, gry
from przyczyny import *
H = os.path.dirname(os.path.abspath(__file__)); L = lambda f: [json.loads(l) for l in open(os.path.join(H, f), encoding="utf8")]; Q, WZ = L("pytania.jsonl"), L("wzorzec.jsonl")
A.BIEG = lambda: "x"; A.ILE = 1500; _o, _f, _O, _F = A.ocen, A.fakty, {}, {}   # szybciej: mniej losowan, a ta sama ocena i kartka licza sie raz
def _ocen(u, inv, a, b):
    k = (u, a, b, str(inv))
    if k not in _O: _O[k] = _o(u, inv, a, b)
    return dict(_O[k])
def _fakty(q):
    if q["miejsce"] not in _F: _F[q["miejsce"]] = _f(q)
    return _F[q["miejsce"]]
A.ocen, A.fakty = _ocen, _fakty
def oc(k, t): return {"id": k, "verdict": "bad" if t == "mixed" else t, "kind": {"bad": "false", "mixed": "mixed"}.get(t), "all": t == "good", "sure": True, "quote": None}
KTO = {"e": "gpt", "f": "sonnet", "m": "koordynator", "s": "koordynator slepo"}
def uruchom(*a):
    b = io.StringIO(); sys.argv = ["a", *a]
    try:
        with contextlib.redirect_stdout(b): A.main()
    except SystemExit as x: return "STOP " + str(x)
    return b.getvalue()
def bieg(ocena, dobre=lambda q, w, l: False, psuj=lambda R, E, F: None, moje=None, brak=lambda q, w, l: False, miesza=None, forma="bad", slepe=lambda x: x):
    os.chdir(tempfile.mkdtemp()); R, V = [], {}
    for n, X in (("pytania.jsonl", Q), ("wzorzec.jsonl", WZ)): open(n, "w", encoding="utf8").writelines(json.dumps(q) + "\n" for q in X)
    for q in Q:
        for w in q["pytania"]:
            for l in (1, 2, 3):
                r = dict(miejsce=q["miejsce"], unit=q["unit"], wersja=w, los=l, bieg="x", pytanie_sha=hashlib.sha256(q["pytania"][w].encode()).hexdigest(), krokA={"odrazu": None, "mysl": "x" * 300, "przepis": q["linia"], "inna": "The line: " + str(q["inna"])}[w], zetonyA=5, zetonyB=5, limitA=False, limitB=False, limitC=False,
                         dlaczego="" if brak(q, w, l) else "x", polecenie=(plan(q["unit"], q["plecak"]) if dobre(q, w, l) else q["polecenie"])); R.append(r); V[A.klucz(r)] = ocena(q, w, l)
    if miesza: random.Random(miesza).shuffle(R)
    def zapisz(p, X): open(p, "w", encoding="utf8").writelines(json.dumps({**x, **({"kto": KTO[p]} if p in KTO else {})}) + "\n" for x in X)
    zapisz("r", R); uruchom("r"); wz = {A.skrot("wzorzec", "x", i, x["why"]): x["ocena"] for i, x in enumerate(WZ)}; ids = [json.loads(l)["id"] for l in open("do-oceny.jsonl", encoding="utf8")]
    E = [oc(k, wz.get(k) or V.get(k) or forma) for k in ids]; F = [dict(x) for x in E]; psuj(R, E, F); zapisz("r", R); zapisz("e", E); zapisz("f", F)
    zapisz("m", moje(E, F) if moje else []); t = uruchom("r", "e", "f", "m")
    if "BEZ WERDYKTU: brakuje moich slepych" not in t or slepe is None: return t
    P = {x["id"]: x for x in E}; zapisz("s", [slepe(P[json.loads(l)["id"]]) for l in open("zgodne-40.jsonl", encoding="utf8")]); return uruchom("r", "e", "f", "m", "s")
def wn(t): return [x.split("WNIOSEK: ")[1].split(" / ")[0].split(" (")[0] for x in t.split("\n") if "WNIOSEK" in x]
def lin(t, p, od="GLOWNA"): return next(x for x in t[t.index(od):].split("\n") if x.startswith(p))
def los(*a): return int(hashlib.sha256("|".join(map(str, a)).encode()).hexdigest()[:8], 16) / 16**8
D, Z = (lambda q, w, l: "good"), (lambda q, w, l: "bad"); BR, LE, GO = "BEZ DUZEJ ROZNICY", "LEPIEJ", "GORZEJ"
def p1(): t = bieg(lambda q, w, l: "good" if w == "mysl" else "bad"); return "tylko rozumowanie dobre " + str(wn(t)), wn(t) == [LE, BR, LE]
def p2(): t = bieg(lambda q, w, l: "bad" if w == "mysl" else "good"); return "rozumowanie szkodzi", wn(t) == [GO, BR, GO]
def p3(): t = bieg(lambda q, w, l: "good" if w == "przepis" else "bad"); return "pomaga tylko wlasciwa linia", wn(t) == [BR, LE, GO]
def p4(): t = bieg(lambda q, w, l: "good" if w in ("przepis", "inna") else "bad"); return "pomaga kazde przepisanie: wlasciwa wobec innej bez roznicy", wn(t) == [BR, BR, GO] and "100.0" in lin(t, "   opis: inna linia - od razu")
def p5(): t = bieg(lambda q, w, l: "good" if los(q["miejsce"], w, l) < .5 else "bad"); return "bez roznicy, losowo " + str(wn(t)), not set(wn(t)) & {LE, GO}
def p6(): t = bieg(lambda q, w, l: "good" if los(q["miejsce"], w, l) < (.6 if w == "mysl" else .4) else "bad"); x = lin(t, "rozumowanie - od razu"); return "prawdziwe +20 wykryte " + x[72:], wn(t)[0] == LE and 13 < float(x[72:].split("[")[0]) < 27
def p7(): t = bieg(D, brak=lambda q, w, l: w == "mysl" and l == 1); x = lin(t, "rozumowanie - od razu"); return "puste wyjasnienie liczy sie jako nienazwane " + x[72:], "-33.3 [-33.3, -33.3]" in x
def p8(): t = bieg(lambda q, w, l: "mixed" if w == "mysl" else "bad"); return "trafne z nieprawda: liczy sie w pierwszej mierze, nie w drugiej", wn(t)[0] == LE and " 0.0 [0.0, 0.0]" in lin(t, "rozumowanie - od razu", "DRUGA") and "100.0" in lin(t, "rozumowanie - od razu")
def p9(): t = bieg(D, dobre=lambda q, w, l: w == "przepis"); a = lin(t, "   wlasciwa linia - inna linia", "POLECENIE"); return "polecenie: lepsze tylko po wlasciwej linii " + a[72:], float(a[72:].split("[")[0]) > 50 and " 0.0 [0.0, 0.0]" in lin(t, "od razu ", "POLECENIE")
def p10(): t = bieg(D, forma="good"); return "gotowa formulka i przepisane linie policzone", "100.0" in lin(t, "   gotowa formulka") and t.count("wskazana linia przepisana 471") == 2
def zmien(F, k, t): next(x for x in F if x["id"] == k).update(oc(k, t))
def p11(): t = bieg(D, psuj=lambda R, E, F: zmien(F, A.klucz(R[0]), "mixed")); return "spor good/mixed bez rozstrzygniecia: bez werdyktu", "do rozstrzygniecia 1" in t and not wn(t)
def p12(): t = bieg(Z, psuj=lambda R, E, F: zmien(F, A.klucz(R[0]), "mixed")); return "spor bad/mixed bez rozstrzygniecia: bez werdyktu", "do rozstrzygniecia 1" in t and not wn(t)
def p13(): t = bieg(D, psuj=lambda R, E, F: zmien(F, A.klucz(R[0]), "bad"), moje=lambda E, F: [oc(x["id"], "bad") for x, y in zip(E, F) if x["verdict"] != y["verdict"]]); return "rozstrzygniecie wchodzi do wyniku", len(wn(t)) == 3 and "99.8" in lin(t, "od razu ")
def _odch(R, E, F): k = {A.skrot("wzorzec", "x", i, WZ[i]["why"]) for i in range(7)}; [x.update(oc(x["id"], "none")) for x in E if x["id"] in k]
def p14(): return "oceniajacy ocenia inaczej niz dawniej: bez werdyktu", "BEZ WERDYKTU: ocenianie" in bieg(D, psuj=_odch)
def p15(): return "brak odpowiedzi: stop", bieg(D, psuj=lambda R, E, F: R.pop()).startswith("STOP NIEPELNY")
def p16(): return "inne pytanie: stop", bieg(D, psuj=lambda R, E, F: R[5].update(pytanie_sha="0")).startswith("STOP INNE")
def p17(): return "brak oceny: stop", bieg(D, psuj=lambda R, E, F: F.pop()).startswith("STOP OCENY")
def p18(): V = lambda q, w, l: "good" if los(q["miejsce"], w, l) < .4 else "bad"; return "kolejnosc zapisu nic nie zmienia", bieg(V, miesza=1) == bieg(V, miesza=2)
def cofnij(f):                                            # podmiany w gry.py tylko na czas jednego przypadku
    def g():
        s = gry.pytaj, gry.stoi, gry.urllib.request.urlopen, gry.time.sleep
        try: return f()
        finally: gry.pytaj, gry.stoi, gry.urllib.request.urlopen, gry.time.sleep = s
    return g
@cofnij
def p19():                                                # falszywy serwer: co naprawde idzie do modelu
    wyw = []; gry.pytaj = lambda p, z, ile, stop: (wyw.append((p, ile, tuple(stop), z)), (" KROK \n" if stop[0] in ("</reasoning>", "</line>") else " zdanie\n dalej " if "</why>" in stop else " get 1 x", 3, False, stop[0]))[1]
    q = next(q for q in Q if q["inna"]); O = {}; P = {}
    for w in gry.WERSJE: wyw.clear(); O[w] = gry.odpowiedz(q, w, 1); P[w] = list(wyw)
    r = {w: gry.ramka(q["pytania"][w]) for w in P}; K = lambda w: f"<{gry.ZNAK[w]}>\nKROK\n</{gry.ZNAK[w]}>\n"; dalej = {w: [p[len(r[w]):] for p, *_ in P[w]] for w in P}
    dobrze = dalej["odrazu"] == ["<why>", "<why>zdanie dalej</why>\n<command>"] and all(dalej[w] == [f"<{gry.ZNAK[w]}>\n", K(w) + "<why>", K(w) + "<why>zdanie dalej</why>\n<command>"] for w in ("mysl", "przepis", "inna"))
    return "kroki B i C takie same, rozni sie tylko A; ziarna rozne", dobrze and all(P[w][-2][1:3] == P["odrazu"][-2][1:3] and P[w][-1][1:3] == P["odrazu"][-1][1:3] for w in P) and len({x[3] for w in P for x in P[w]}) == 11 and O["mysl"]["dlaczego"] == "zdanie dalej" and O["mysl"]["polecenie"] == "get 1 x" and O["odrazu"]["krokA"] is None
def p20():                                                # pytania roznia sie tylko zdaniem o kroku A, a linie sa dobre
    ok = True
    for q in Q:
        P = q["pytania"]; pocz = os.path.commonprefix(list(P.values())); kon = {p.split("in exactly this form:")[1] for p in P.values()}; ok &= len(kon) == 1 and pocz.endswith(f"The game refused move {q['nr']}. ") and f"Move {q['nr']}: {q['polecenie']}\n" in " ".join(pocz.split(" ")) and f"Move {q['nr'] + 1}:" not in pocz
        if q["linia"]: l = pocz.split("Goal:")[0].split("\n"); ok &= q["linia"] in l and q["inna"] in l and q["linia"] != q["inna"] and f"at the top that makes {A.re.match(r'craft [0-9]+ (.+?) using ', q['linia'])[1]}." in P["przepis"] and f"at the top that makes {A.re.match(r'craft [0-9]+ (.+?) using ', q['inna'])[1]}." in P["inna"]
        ok &= not any("think>" in p for p in P.values())
    return "pytania: wspolny poczatek i koniec, obie linie sa na liscie", ok
def p21(): t = bieg(lambda q, w, l: "good" if w == "mysl" and "zla ilosc" in q["odpowiadaja"] else "bad"); return "poprawa tylko tam, gdzie zla jest ilosc: nazwane po imieniu", "LEPIEJ / POPRAWA TYLKO TAM, GDZIE ZLA BYLA ILOSC" in t and "TRAFNIEJ" not in t
def p22(): t = bieg(lambda q, w, l: "good" if w == "mysl" else "bad"); return "poprawa wszedzie: trafniej nazywa", "LEPIEJ / TRAFNIEJ NAZYWA PRZYCZYNE" in t
def _uc(R, E, F):                                         # uciete zdania sa zle tylko dlatego, ze uciete
    for r in R: r["limitB"] = r["wersja"] == "odrazu" and r["los"] == 1
def p23(): t = bieg(lambda q, w, l: "bad" if w == "odrazu" and l == 1 else "good", psuj=_uc); return "przewaga tylko z ucietych zdan: OTWARTE", wn(t)[0] == "OTWARTE" and "33.3" in lin(t, "rozumowanie - od razu") and " 0.0 [0.0, 0.0]" in lin(t, "      bez ucietych")
def _dwa(R, E, F):                                        # GPT widzi poprawe, Sonnet pogorszenie
    W_ = {A.klucz(r): r["wersja"] for r in R}
    for x in F:
        if x["id"] in W_: x.update(oc(x["id"], "bad" if W_[x["id"]] == "mysl" else "good"))
def p24(): t = bieg(lambda q, w, l: "good" if w == "mysl" else "bad", psuj=_dwa, moje=lambda E, F: [x for x, y in zip(E, F) if x["verdict"] != y["verdict"]]); return "oceniajacy maja przeciwne znaki: OTWARTE", wn(t)[0] == "OTWARTE" and "-100.0" in lin(t, "      wedlug samego Sonneta")
def p25(): t = bieg(D, slepe=None); return "bez moich slepych ocen: bez werdyktu", "brakuje moich slepych ocen 40" in t and not wn(t)
def p26():
    n = []; f = lambda x: (n.append(1), oc(x["id"], "bad") if len(n) <= 3 else x)[1]; t = bieg(D, slepe=f); return "3 slepe oceny inne: trzeba przeczytac wszystkie", "przeczytac wszystkie zgodne" in t and not wn(t)
def p27(): n = []; f = lambda x: (n.append(1), oc(x["id"], "bad") if len(n) <= 1 else x)[1]; return "1 slepa ocena inna i niewpisana: stop", bieg(D, slepe=f).startswith("STOP MOJE SLEPE")
def p28(): t = bieg(lambda q, w, l: "good" if w != "inna" else "bad"); return "szkodzi tylko inna linia: przepis nie dostaje pochwaly", wn(t)[1] == LE and "NIEPEWNY, mogla zaszkodzic" in t
def p29(): t = bieg(lambda q, w, l: "good" if w == "przepis" else "bad"); return "przepis lepszy tez od odpowiedzi od razu", "TAK, takze wobec" in t and "takze bez nieprawdy: TAK" in t
def p30(): t = bieg(lambda q, w, l: "mixed" if w == "mysl" else "bad"); return "sama poprawa z nieprawda: ostrzezenie", "takze bez nieprawdy: NIE WIADOMO" in t
@cofnij
def p31():                                                # prawdziwe pytaj() z podstawionym serwerem: limit, ponowienie, STOP
    wys = []; stan = {"n": 0, "stop": False}
    class Odp(io.BytesIO): pass
    def otworz(rq, timeout):
        b = json.loads(rq.data); wys.append(b); stan["n"] += 1
        if stan["n"] == 1: raise OSError("zerwane")
        t, f, s = [("mysle dlugo", "length", None), ("bo tak", "stop", "<command>"), ("\nget 1 bone\nx", "stop", "</command>")][stan["n"] - 2]
        return Odp(json.dumps({"choices": [{"text": t, "finish_reason": f, "stop_reason": s}], "usage": {"completion_tokens": 7}}).encode())
    gry.urllib.request.urlopen = otworz; gry.time.sleep = lambda s: None; gry.stoi = lambda: stan["stop"]; q = Q[0]; r = gry.odpowiedz(q, "mysl", 2); P = gry.ramka(q["pytania"]["mysl"]) + "<reasoning>\n"
    d = [b["prompt"][len(P):] for b in wys] == ["", "", "mysle dlugo\n</reasoning>\n<why>", "mysle dlugo\n</reasoning>\n<why>bo tak</why>\n<command>"] and [b["max_tokens"] for b in wys] == [1500, 1500, 90, 60] and wys[0] == wys[1] and wys[2]["stop"] == ["</why>", "<command>"] and all(b["temperature"] == .7 and b["model"] == gry.MODEL for b in wys)
    d &= (r["limitA"], r["stanalA"], r["limitB"], r["stanalB"], r["polecenie"]) == (True, None, False, "<command>", "get 1 bone"); stan["stop"] = True; n = len(wys)
    try: gry.odpowiedz(q, "odrazu", 1); d = False
    except gry.Stoj: d &= len(wys) == n
    return "limit, ponowienie po bledzie i STOP przed kazdym zapytaniem", d
def _obaj(R, E, F):                                       # obaj widza pogorszenie, a koordynator rozstrzyga odwrotnie
    W_ = {A.klucz(r): r["wersja"] for r in R}
    for X, t in ((E, "mixed"), (F, "good")): [x.update(oc(x["id"], "bad" if W_[x["id"]] == "mysl" else t)) for x in X if x["id"] in W_]
def p32():
    t = bieg(Z, psuj=_obaj, moje=lambda E, F: [oc(x["id"], "bad") if x["verdict"] != y["verdict"] else oc(x["id"], "good") for x, y in zip(E, F) if A_moje(x, y)], slepe=lambda x: oc(x["id"], "good")); return "obaj oceniajacy przeciw rozstrzygnieciom koordynatora: OTWARTE", wn(t)[0] == "OTWARTE" and "100.0" in lin(t, "rozumowanie - od razu") and "-100.0" in lin(t, "      wedlug samego GPT")
WZ_ID = {A.skrot("wzorzec", "x", i, x["why"]) for i, x in enumerate(WZ)}
def A_moje(x, y): return x["id"] not in WZ_ID and (x["verdict"] != y["verdict"] or x["verdict"] == "bad" and x["kind"] == "false")
def p33():
    w = []
    for a in (("r", "e", "e"), ("r", "f", "e"), ("r", "e", "f", "e"), ("r", "e", "f", "m", "e")): bieg(D, slepe=None); w.append(uruchom(*a).startswith("STOP TO NIE SA OCENY"))
    return "oceny nie od tego, od kogo trzeba: stop", w == [True] * 4
def p34():                                                # dokladne zero nie jest poprawa: +1/3 i -1/3 na miejscach z dobra iloscia
    b = [q["miejsce"] for q in Q if "zla ilosc" not in q["odpowiadaja"]]; g = {b[0]: (1, 2 / 3), b[1]: (0, 1 / 3)}
    v = lambda q, w, l: "good" if w == "mysl" and "zla ilosc" in q["odpowiadaja"] or q["miejsce"] in g and l <= round(3 * g[q["miejsce"]][w != "mysl"]) else "bad"; t = bieg(v); return "zerowa zmiana przy dobrej ilosci nie daje pochwaly", "GDZIE ZLA BYLA ILOSC" in t and "TRAFNIEJ" not in t
def p35():                                                # publiczny plan: brak wersji, brak sumy, komplet
    import zestaw as Z_; s = Z_.H, Z_.bieg_id, Z_.spis, Z_.urllib.request.urlopen; Z_.H = tempfile.mkdtemp(); Z_.bieg_id = lambda: "abcd"; Z_.spis = lambda: "11  a\n22  b\n"; adr = []; tresc = [""]; w = []
    def u(a, timeout): adr.append(a); return io.BytesIO(tresc[0].encode())
    Z_.urllib.request.urlopen = u
    try:
        for plik, t in ((None, ""), ("file:///x", "abcd 11  a 22  b"), ("a" * 40, "abcd\n11  a\n"), ("a" * 40, "11  a\n22  b"), ("a" * 40, "abcd\n11  a\n22  b\n")):
            if plik: open(os.path.join(Z_.H, "PUBLICZNY"), "w").write(plik + "\n")
            tresc[0] = t
            try: Z_.publiczny(); w.append(True)
            except RuntimeError: w.append(False)
    finally: Z_.H, Z_.bieg_id, Z_.spis, Z_.urllib.request.urlopen = s
    return "plan publiczny: tylko pelny i tylko z naszego GitHuba", w == [False] * 4 + [True] and len(adr) == 3 and all(a.startswith("https://raw.githubusercontent.com/krapcys1-maker/adaptive-agent-memory-research/" + "a" * 40) for a in adr)
def p36():                                                # oceniajacy: STOP, wznowienie, cudzy plik
    import sedzia as S_; s = S_.zapytaj, S_.stoi; os.chdir(tempfile.mkdtemp()); X = [{"id": f"i{n}", "why": "w", "facts": "f"} for n in range(90)]; open("we", "w").writelines(json.dumps(x) + "\n" for x in X); st = [False]; n = []
    def pyt(kto, t): n.append(kto); return "\n".join(json.dumps(oc(json.loads(l)["id"], "good")) for l in t.split("\nInput:\n")[1].split("\n") if l)
    S_.zapytaj, S_.stoi = pyt, lambda: st[0]; k = []
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for kto, stop in (("gpt", True), ("gpt", False), ("gpt", False), ("sonnet", False)): st[0] = stop; sys.argv = ["s", kto, "we", "wy"]; k.append((S_.main(), len(n)))
    finally: S_.zapytaj, S_.stoi = s
    return "oceniajacy: STOP przed zapytaniem, wznowienie, cudzy plik odrzucony " + str(k), k == [(4, 0), (0, 3), (0, 3), (8, 3)]
def jeden(n): return globals()[n]()
if __name__ == "__main__":
    N = [f"p{i}" for i in range(1, 37)]; zle = 0
    with ProcessPoolExecutor(4) as X:
        for co, w in X.map(jeden, N): zle += not w; print("ok " if w else "ZLE", co, flush=True)
    print("WSZYSTKO DOBRZE" if not zle else f"ZLYCH {zle}")
