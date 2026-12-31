"""Kontrola limitu odpowiedzi, przed pierwsza gra. Bierze 100 ucietych odpowiedzi z PROBY (po 25 z kazdej wersji), odtwarza ich pytania i pyta drugi raz z tym samym ziarnem i limitem 4096.
Regula z PLANU: co najmniej 80 ze 100 (i co najmniej 15 z 25 w kazdej wersji) konczy sie samo i ma polecenie -> 4096 dla wszystkich wersji, inaczej 2048. Gdy przy wybranym limicie calosc ma trwac ponad MAKS godzin, nie rusza (plik NIE).
uzycie: limit.py          kontrola z modelem (WSL, przez calosc.sh); limit.py --sucho   bez modelu: odtworzenie pytan i godziny przy roznych dlugosciach"""
import collections as C, json, os, random, statistics as S, sys
from concurrent.futures import ThreadPoolExecutor
import gry; from zestaw import H, PR, bieg_id, sciezka, staly_limit, stoi, suma
MAKS = 45; ZAPAS = 1.08       # zapas: starty serwera, proba, gry przerwane rano
GIER = 76 * 3; STARE = ("brak", "obojetna", "prawdziwa", "falszywa"); GODZIN_PROBY = 5 + 9 / 60      # 18:09-23:18
def czytaj(p): return [json.loads(l) for l in open(sciezka(PR + p), encoding="utf8")]
def pytania():                                           # uciete odpowiedzi proby razem z odtworzonym pytaniem; skrot musi sie zgadzac
    N = {(z["u"], w): z["notatki"].get(w) for z in czytaj("zadania.jsonl") for w in STARE}; X = []
    for r in czytaj("wyniki.jsonl"):
        t = gry.zadanie(r["u"]); e = gry.TextCraftEnv(gry.swiat(), t, 50, clear=False); cur, _ = e.reset(); hist = []
        for i, k in enumerate(r["kroki"], 1):
            p = gry.tresc(t, hist, cur, N[r["u"], r["wersja"]]); assert suma(p)[:16] == k["pytanie_sha"], "inne pytanie niz w probie"
            if k["koniec"] == "length": X.append({"u": r["u"], "wersja": r["wersja"], "gra": r["gra"], "krok": i, "ziarno": k["ziarno"], "p": p, "stara": k["odpowiedz"]})
            hist.append((cur, k["polecenie"])); cur, *_ = e.step(k["polecenie"])
    return X
def wybor(X): rn = random.Random(4096); return [x for w in STARE for x in rn.sample([y for y in X if y["wersja"] == w], 25)]
def godziny(dlugosc):                                    # dlugosc: wersja -> sredni koszt odpowiedzi, ktora przy 2048 byla ucieta. Liczba ruchow jak w probie (ostroznie: mniej straconych ruchow to raczej krotsze gry)
    R = czytaj("wyniki.jsonl"); tempo = sum(k["zetony"] for r in R for k in r["kroki"]) / GODZIN_PROBY
    na_gre = {w: S.fmean(sum(dlugosc[w] if k["koniec"] == "length" else k["zetony"] for k in r["kroki"]) for r in R if r["wersja"] == w) for w in STARE}; na_gre["regula"] = S.fmean(na_gre[w] for w in STARE[1:])
    return GIER * sum(na_gre.values()) / tempo
def rozstrzygnij(O):
    dobre = sum(o["koniec"] == "stop" and o["znacznik"] for o in O); W = C.Counter(o["wersja"] for o in O if o["koniec"] == "stop" and o["znacznik"]); lim = 4096 if dobre >= 80 and min(W[w] for w in STARE) >= 15 else 2048
    d = {w: S.fmean(o["zetony"] for o in O if o["wersja"] == w) if lim == 4096 else 2048 for w in STARE}; return {"dobre": dobre, "z": len(O), "limit": lim, "godzin": godziny(d) * ZAPAS, "ten_sam_poczatek": sum(o["ten_sam_poczatek"] for o in O), "zetony_ucietych": {w: round(v) for w, v in d.items()}, "dobre_w_wersji": dict(C.Counter(o["wersja"] for o in O if o["koniec"] == "stop" and o["znacznik"]))}
def main():
    b = bieg_id(); assert staly_limit() is None, "LIMIT jest staly, kontroli nie ma"; assert not os.path.exists("limit.json"), "limit juz ustalony"
    def jedno(x):
        if stoi(): raise gry.Stoj
        t, zet, kon, puste = gry.pytaj(x["p"], x["u"], x["gra"], x["krok"], ile=4096, seed=x["ziarno"]); return {**{k: v for k, v in x.items() if k not in ("p", "stara")}, "odpowiedz": t, "zetony": zet, "koniec": kon, "puste": puste, "znacznik": (gry.parse_action(t)[0] or "").startswith(("craft ", "get ", "inventory")), "ten_sam_poczatek": t[:4000] == x["stara"][:4000]}
    try:
        with ThreadPoolExecutor(16) as P: O = list(P.map(jedno, wybor(pytania())))
    except gry.Stoj: return 4
    open("kontrola-limitu.jsonl", "w", encoding="utf8", newline="\n").write("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in O)); w = rozstrzygnij(O); print(w)
    if w["godzin"] > MAKS: open("NIE", "w").write(f"calosc trwalaby ok. {w['godzin']} h, potrzebna zgoda wlasciciela"); open("limit-szacunek.json", "w").write(json.dumps(w)); return 4
    json.dump({"bieg": b, **w}, open("limit.json.tmp", "w")); os.replace("limit.json.tmp", "limit.json"); return 0
if __name__ == "__main__":
    os.chdir(H)
    if sys.argv[1:] == ["--sucho"]:
        X = pytania(); Y = wybor(X); print("ucietych", len(X), "wybranych", len(Y), C.Counter(y["wersja"] for y in Y), "zadan", len({y["u"] for y in Y}), "najdluzsze pytanie, znakow", max(len(x["p"]) for x in X))
        for d in (2048, 2400, 2700, 3000, 3300): print(d, round(godziny(dict.fromkeys(STARE, d)), 1), "h")
        sys.exit()
    sys.exit(main())
