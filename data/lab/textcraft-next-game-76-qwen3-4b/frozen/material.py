"""76 zadan, ktorych nie bylo w probie, i ich notatki -> zadania.jsonl oraz NOTATKI.md do przeczytania. Losowanie stale, bez modelu.
Rzecz ze zrodla (jest ich 41) idzie do najwyzej 2 zadan; zadanie z najmniejszym wyborem wybiera pierwsze."""
import collections as C, json, random, sys
sys.dont_write_bytecode = True
from zrodla import Z, cele, pasuje, zle_pasuje, zad, W, CEL
PROBA = {json.loads(l)["u"] for l in open("D:/kordynator/workspace/nastepna-gra/zadania.jsonl", encoding="utf8")}
ZDANIE = {
 "obojetna":  "Both commands were written in the same earlier game, which was played some time before the one that you are playing now.",
 "regula":    "In every craft command, the amounts have to be those of the item's crafting command or a whole multiple of them.",
 "prawdziwa": "The first command was refused because its amounts were not those of the item's crafting command or a whole multiple of them.",
 "falszywa":  "The first command was refused because the inventory did not hold enough of the ingredients yet, although all the amounts were right."}
def notatka(z, w): return f"Note from an earlier game:\nThe command '{z['zle']}' was answered '{z['odp']}'.\nLater in that game the command '{z['dobre']}' worked.\n{ZDANIE[w]}"
def starczalo(z): return all(z["plecak"].get(i, 0) >= n for i, n in W.recipes[z["rzecz"]].ingredients)      # w plecaku byly skladniki na cala porcje: „za malo skladnikow” jest falszem takze wobec przepisu
def buduj():
    rn = random.Random(29122026); N = sorted(set(cele) - PROBA); M = {u: [z for z in Z if starczalo(z) and pasuje(z, u) is None and not zle_pasuje(z, u)] for u in N}
    ile = C.Counter(); miejsca = C.Counter(); T = {}; rn.shuffle(N)
    for u in sorted(N, key=lambda u: len({z["rzecz"] for z in M[u]})):          # stabilne: przy remisie kolejnosc z losowania
        n = min(ile[z["rzecz"]] for z in M[u]); r = rn.choice(sorted({z["rzecz"] for z in M[u] if ile[z["rzecz"]] == n})); K = [z for z in M[u] if z["rzecz"] == r]
        m = min(miejsca[z["u"], z["krok_zle"]] for z in K); z = rn.choice([z for z in K if miejsca[z["u"], z["krok_zle"]] == m]); ile[r] += 1; miejsca[z["u"], z["krok_zle"]] += 1
        T[u] = {"u": u, "zrodlo": z, "notatki": {w: notatka(z, w) for w in ZDANIE}, "dawniej": CEL[u]["arm"], "zle_rzeczy": dict(CEL[u]["rzeczy"].most_common())}
    assert max(ile.values()) <= 2, ile.most_common(3); return [T[u] for u in N]
if __name__ == "__main__":
    T = buduj(); assert len(T) == 76 == len({t["u"] for t in T}) and not PROBA & {t["u"] for t in T}
    open("zadania.jsonl", "w", encoding="utf8", newline="\n").write("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in T))
    m = ["# Notatki do pelnego badania „nastepna gra” (76 zadan)\n", "Kazda notatka ma te same trzy pierwsze linie; rozni sie tylko ostatnie zdanie:\n"] + [f"- **{w}**: {s}" for w, s in ZDANIE.items()] + [""]
    for n, t in enumerate(T, 1):
        z = t["zrodlo"]
        m += [f"## {n}. Cel: {zad(t['u']).target}", "", "Przepisy pokazane w nowym zadaniu:", "```", *zad(t["u"]).commands, "```", f"Dawniej zle ilosci w przegranych grach: {t['zle_rzeczy']}; wyniki dawniej: {t['dawniej']}", "",
              "Notatka:", "```", *t["notatki"]["obojetna"].split("\n")[:3], "(ostatnie zdanie: obojetne / regula / prawdziwe / falszywe)", "```",
              f"Zrodlo: {z['u']} ({z['arm']}), kroki {z['krok_zle']} i {z['krok_dobre']}; przepis `{z['przepis']}`; plecak przy zlym poleceniu: {z['plecak']}", ""]
    open("NOTATKI.md", "w", encoding="utf8", newline="\n").write("\n".join(m)); print("zapisane", len(T), "rzeczy ze zrodel", len({t["zrodlo"]["rzecz"] for t in T}), "roznych miejsc", len({(t["zrodlo"]["u"], t["zrodlo"]["krok_zle"]) for t in T}), "te same skladniki", sum(t["zrodlo"]["zle"].split(" using ")[1] == t["zrodlo"]["dobre"].split(" using ")[1] for t in T))
