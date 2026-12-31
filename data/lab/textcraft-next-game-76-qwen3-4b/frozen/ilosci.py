"""Zle ilosci licznikiem odpornym na literowki (podkreslniki, liczba pojedyncza i mnoga, "and" zamiast przecinka) i pierwsza proba z wlasciwymi skladnikami na kazda rzecz. Bez modelu.
Zla ilosc: polecenie craft na rzecz, ktorej przepis widac w zadaniu, z dobrymi skladnikami, a liczby nie sa przepisem ani jego wielokrotnoscia."""
from przyczyny import rozbior, pokazany
def ocena(u, a):                                          # None: to nie jest polecenie o dobrych skladnikach; inaczej (rzecz, czy ilosc zla)
    d = rozbior(u, a or "None", {})
    if d["typ"] != "craft" or not d["z"] or not pokazany(u, d["z"]) or d["obce"] or d["brakuje"]: return None
    return d["z"], "zla ilosc" in d["p"]
def policz(r):
    X = [o for o in (ocena(r["u"], k["polecenie"]) for k in r["kroki"]) if o]; pierwsze = {}
    for x, zla in X: pierwsze.setdefault(x, zla)
    return {"zle": sum(z for _, z in X), "proby": len(X), "pierwsze": len(pierwsze), "pierwsze_dobre": sum(not z for z in pierwsze.values())}
if __name__ == "__main__":                               # porownanie z liczbami Atlasa z proby: 20,7 / 16,0 / 10,9 / 18,9
    import json, statistics as S
    R = [json.loads(l) for l in open("D:/kordynator/workspace/nastepna-gra/wyniki.jsonl", encoding="utf8")]
    for w in ("brak", "obojetna", "prawdziwa", "falszywa"): P = [policz(r) for r in R if r["wersja"] == w]; print(w, round(S.fmean(p["zle"] for p in P), 1), "pierwsza dobra", sum(p["pierwsze_dobre"] for p in P), "z", sum(p["pierwsze"] for p in P))
