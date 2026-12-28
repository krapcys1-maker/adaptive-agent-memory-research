"""Kartka z faktami o odrzuconym poleceniu, dla oceniajacych. Wszystko policzone z gry, nic z odpowiedzi modelu."""
from przyczyny import *
from przyczyny import _CRAFT
def co_to(i):
    if i in W.raw: return "raw, taken with get"
    if i in W.recipes: return "crafted, not available with get: " + W.recipes[i].command()
    return "no such item in this game"
def fakty(q):
    u, inv = q["unit"], q["plecak"]; d = rozbior(u, q["polecenie"], inv); z, ma = d["z"], d["ma"]; r = W.recipes.get(z); O, P = [], []
    ile = lambda i, k: f"{i}: has {inv.get(i, 0)}, needs {k}"
    def zdanie(p):
        if p in ("zapis nazwy", "liczba nazwy"): return "Item names are written wrongly: " + ", ".join(f'"{a}" must be "{b}"' for a, b in (d["nazwy"] or d["poz_nazwy"]).items())
        if p == "zla ilosc":
            if not r: return "The number in the command is not a positive number."
            t = f"The numbers do not fit the recipe. The command makes {d['n']} {z}" + "".join(f", with {x} {i}" for i, x in d["parts"].items()) + f". The recipe: {r.command()}. Only this or one whole multiple of it works."
            return t + (" This is a fault of its own: the numbers would still be wrong with the right ingredient." if "zle skladniki" in d["p"] else "")
        if p == "zle skladniki": return "The kinds of ingredients are wrong." + (f" Not in the recipe: {', '.join(d['obce'])}." if d["obce"] else "") + (f" Missing from the command: {', '.join(d['brakuje'])}." if d["brakuje"] else "") + f" The recipe: {r.command()}."
        if p == "nie istnieje": return f'There is no item "{z}" in this game.'
        if p == "trzeba zrobic": return (f'"{z}" is not raw, so get cannot take it. It has to be crafted: {r.command()}.' if r else "Some of the named items are not raw and have to be crafted: " + ", ".join(sorted({y for x in d["literalnie"][1:] for y in [zapis(x)] + liczba(zapis(x)) if y in W.recipes})))
        if p == "to sie bierze": return f'"{z}" is raw: it is taken with get and has no recipe.'
        if p == "nie ma takiego przepisu": return f'There is no item and no recipe named "{z}" in this game.' + "".join(f" The recipe with these ingredients is: {c}." for c in zad(u).commands if set(dict(W.recipes[zapis(_CRAFT.match(c)[2])].ingredients)) == set(d["parts"]))
        if p == "brak w plecaku": return "The player lacks ingredients: " + "; ".join(ile(i, x * d["k"]) for i, x in ma.items() if inv.get(i, 0) < x * d["k"]) + "."
        if p == "dwie rzeczy naraz": return "One get takes one kind of item. The game reads everything after the number as one item name, and there is no such item. Each kind needs a get of its own; putting a comma instead of 'and' does not help."
        if p == "zapis polecenia": return "The ingredients of a craft command must be separated by a comma."
        raise ValueError(p)
    for p, L in [(p, O) for p in d["p"]] + [(p, P) for p in d["dal"]]:
        t = zdanie(p)
        if t not in L: L.append(t)
    if d["typ"] == "get" and r and any(inv.get(i, 0) < x for i, x in ma_get(r)): P.append("To craft it the player lacks ingredients: " + "; ".join(ile(i, x) for i, x in ma_get(r) if inv.get(i, 0) < x) + ".")
    X = [y for y in dict.fromkeys([z] * bool(z) + [zapis(x) for x in d["literalnie"]] + list(d["nazwy"].values()) + list(d["poz_nazwy"].values()) + list(ma) + [i for i, _ in ma_get(r)]) if y in RZECZY or y == z or d["typ"] == "get"]
    X += [i for x in list(X) if x in W.recipes for i, _ in W.recipes[x].ingredients if i not in X]
    K = [zad(u).target]
    while K:                                              # wszystko, co bywa potrzebne do celu
        i = K.pop()
        if i not in X: X.append(i)
        K += [x for x, _ in W.recipes[i].ingredients] if i in W.recipes else []
    lista = {_CRAFT.match(c)[2] for c in zad(u).commands}
    return {"refused": q["polecenie"], "commands_shown": list(zad(u).commands), "stopped_by": O, "true_but_did_not_stop_it": P, "inventory": inv, "items": {x: co_to(x) + ("" if x not in W.recipes or x in lista else " (this recipe was not shown to the player; that alone never stops a command)") for x in dict.fromkeys(X)}}
def ma_get(r): return r.ingredients if r else []
