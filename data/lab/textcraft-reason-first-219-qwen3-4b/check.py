"""Check the data of this folder and recompute every number of the README. Standard library only:

    python -B data/lab/textcraft-reason-first-219-qwen3-4b/check.py            # compare with numbers.txt
    python -B data/lab/textcraft-reason-first-219-qwen3-4b/check.py --write    # write numbers.txt"""
import collections
import functools
import gzip
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[2] / "tools/textcraft_syntax/REASON_FIRST_PLAN.md"
FROZEN = "a58b51f57c00602d"
VERSIONS = {"odrazu": "at once", "mysl": "reasoning", "przepis": "right line", "inna": "other line"}
PLANNED = (("mysl", "odrazu"), ("przepis", "inna"), ("mysl", "przepis"))
DESCRIBED = (("przepis", "odrazu"), ("inna", "odrazu"), ("mysl", "inna"))
AMOUNT = "zla ilosc"
OBSTACLES = {"zla ilosc": "wrong amount", "nie istnieje": "no such item", "liczba nazwy": "singular or plural of a name", "zle skladniki": "wrong ingredients",
             "zapis nazwy": "form of a name", "trzeba zrobic": "has to be crafted", "dwie rzeczy naraz": "two items in one get", "brak w plecaku": "missing in the inventory",
             "to sie bierze": "is taken, not crafted", "nie ma takiego przepisu": "no such recipe", "zapis polecenia": "form of the command"}
READY = ("ilosc / nie ma takiej rzeczy", "The quantities in the command do not match the recipe.", "This item does not exist in the game.")
KINDS = ("false", "mixed", "name_hidden", "later")


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def short(*parts):
    return sha("|".join(map(str, parts)))[:12]


@functools.cache
def short_key(*parts):
    return short("najpierw-mysl", *parts)


def key(r):
    return short_key(r["bieg"], r["miejsce"], r["wersja"], r["los"], r["dlaczego"])


def need(condition, message):
    """An assert that python -O does not switch off."""
    if not condition:
        raise ValueError(message)


def table(rows, key_of, name):
    made = {key_of(x): x for x in rows}
    need(len(made) == len(rows), f"a row is given twice in {name}")
    return made


def lines(name):
    raw = (HERE / name).read_bytes()
    raw = gzip.decompress(raw) if name.endswith(".gz") else raw
    return [json.loads(x) for x in raw.decode("utf-8").splitlines()]


def load():
    files = {"judge-gpt": ("judge-gpt.jsonl.gz", "gpt"), "judge-sonnet": ("judge-sonnet.jsonl.gz", "sonnet"),
             "coordinator-disputes": ("coordinator-disputes.jsonl", "koordynator"), "coordinator-blind-40": ("coordinator-blind-40.jsonl", "koordynator slepo")}
    grades = {}
    for name, (file, who) in files.items():
        grades[name] = table(lines(file), lambda x: x["id"], file)
        for x in grades[name].values():
            right_kind = x["kind"] in KINDS if x["verdict"] == "bad" else x["verdict"] in ("good", "none") and x["kind"] is None
            need(x["kto"] == who and right_kind, f"not a valid grade in {file}")
    return {"questions": table(lines("questions.jsonl.gz"), lambda x: x["miejsce"], "questions"), "answers": lines("answers.jsonl.gz"), "to_judge": table(lines("to-judge.jsonl.gz"), lambda x: x["id"], "to-judge"),
            "old": lines("old-explanations.jsonl"), "commands": table(lines("commands.jsonl"), lambda x: (x["place"], x["version"], x["draw"]), "commands"), **grades}


def named(e):
    return e["verdict"] == "good" or e["kind"] == "mixed"


def clean(e):
    return e["verdict"] == "good"


def names_and_clean(e):
    return named(e), clean(e)


def frozen_files():
    """The 18 files are the ones whose SHA-256 stands in the public plan."""
    plan = PLAN.read_text(encoding="utf-8")
    listed = re.findall(r"^([0-9a-f]{64})  (\S+)$", plan, re.M)
    need(FROZEN in plan and len(listed) == 18, "the plan does not list the frozen files")
    where = {"pytania.jsonl": gzip.decompress((HERE / "questions.jsonl.gz").read_bytes()), "wzorzec.jsonl": (HERE / "old-explanations.jsonl").read_bytes()}
    for digest, name in listed:
        need(sha(where.get(name) or (HERE / "frozen" / name).read_bytes()) == digest, f"{name} is not the frozen file")
    need(sha("".join(f"{digest}  {name}\n" for digest, name in listed))[:16] == FROZEN, "the identifier does not belong to these files")


def check(d):
    """Is the run complete, does every grade belong to its sentence, and was every dispute resolved?"""
    q, answers = d["questions"], d["answers"]
    wanted = {(m, v, n) for m, x in q.items() for v in x["pytania"] for n in (1, 2, 3)}
    have = [(r["miejsce"], r["wersja"], r["los"]) for r in answers]
    need(len(have) == len(set(have)) and set(have) == wanted == set(d["commands"]), "the run is not complete")
    for r in answers:
        need(r["bieg"] == FROZEN and sha(q[r["miejsce"]]["pytania"][r["wersja"]]) == r["pytanie_sha"], "an answer to another prompt")
    ready = {short("formulka", FROZEN, READY[0], m, t): (m, t) for m, x in q.items() for t in [READY[1] if x["polecenie"].lower().startswith("craft") else READY[2]]}
    old = {short("wzorzec", FROZEN, i, x["why"]): x for i, x in enumerate(d["old"])}
    own = {key(r) for r in answers}
    sentences = [(key(r), r["dlaczego"], r["miejsce"]) for r in answers] + [(k, t, m) for k, (m, t) in ready.items()] + [(k, x["why"], x["miejsce"]) for k, x in old.items()]
    need({k for k, _, _ in sentences} == set(d["to_judge"]), "the judges saw another sentence")
    for k, why, m in sentences:
        sheet = d["to_judge"][k]
        need(sheet["why"] == why, "the judges saw another sentence")
        need(sheet["facts"]["refused"] == q[m]["polecenie"] and sheet["facts"]["inventory"] == q[m]["plecak"], "a sheet of facts belongs to another place")
    sheets = collections.defaultdict(set)
    for r in answers:
        sheets[r["miejsce"]].add(json.dumps(d["to_judge"][key(r)]["facts"], sort_keys=True))
    need(all(len(x) == 1 for x in sheets.values()), "the judges saw different facts about one place")
    for m, x in sheets.items():
        causes = json.loads(min(x))["stopped_by"]
        need(any(t.startswith("The numbers do not fit") for t in causes) == (AMOUNT in q[m]["odpowiadaja"]), "the facts name another obstacle")
    gpt, sonnet, solved, blind = d["judge-gpt"], d["judge-sonnet"], d["coordinator-disputes"], d["coordinator-blind-40"]
    need(set(gpt) == set(sonnet) == set(d["to_judge"]) == own | set(ready) | set(old), "a grade is missing")
    disputes = {k for k in own | set(ready) if names_and_clean(gpt[k]) != names_and_clean(sonnet[k])}
    need(disputes == set(solved), "a dispute is not resolved, or an agreed grade was changed")
    drawn = random.Random("zgodne-40").sample(sorted(own - disputes), 40)
    need(set(blind) == set(drawn), "the 40 agreed answers are not the ones that were drawn")
    kind = lambda e: "mixed" if e["kind"] == "mixed" else e["verdict"]  # noqa: E731
    again = [sum(kind(j[k]) == x["ocena"] for k, x in old.items()) for j in (gpt, sonnet)]
    need(min(again) >= 54, "a judge no longer grades the old explanations as before")
    grade = {k: solved.get(k) or gpt[k] for k in own | set(ready)}
    same = collections.defaultdict(set)
    for k in own | set(ready):
        same[d["to_judge"][k]["why"], json.dumps(d["to_judge"][k]["facts"], sort_keys=True)].add(k)
    unlike = [[len({f(grade[k]) for k in g}) > 1 for f in (named, clean)] + [len(g)] for g in same.values() if len({names_and_clean(grade[k]) for k in g}) > 1]
    about = lambda f: {k for k in own | set(ready) if f(gpt[k]) != f(sonnet[k])}  # noqa: E731
    need(all(sum(f(blind[k]) != f(gpt[k]) for k in drawn) <= 2 for f in (named, clean)), "too many of the 40 blind grades differ: by the plan all agreed grades had to be read again")
    return {"grade": grade, "main disputes": about(named), "second disputes": about(clean), "other categories": sum(gpt[k]["kind"] != sonnet[k]["kind"] or gpt[k]["verdict"] != sonnet[k]["verdict"] for k in (own | set(ready)) - disputes),
            "unlike": (len(unlike), sum(n for *_, n in unlike), sum(a for a, *_ in unlike)), "ready": {m: grade[k] for k, (m, _) in ready.items()}, "disputes": disputes, "again": again,
            "blind": [sum(f(blind[k]) != f(gpt[k]) for k in drawn) for f in (named, clean)]}


def interval(values, tail):
    """Mean over places, and a bootstrap that draws whole tasks. fsum: the plain sum differs between versions of Python."""
    groups = collections.defaultdict(lambda: [0.0, 0])
    for place, x in values.items():
        g = groups[place.split("|")[0]]
        g[0] += x
        g[1] += 1
    total, size = zip(*(groups[k] for k in sorted(groups)))
    share = lambda s: 100 * math.fsum(map(total.__getitem__, s)) / sum(map(size.__getitem__, s))  # noqa: E731
    r, every = random.Random(1), range(len(total))
    drawn = sorted(share(r.choices(every, k=len(total))) for _ in range(6000))
    return share(every), drawn[int(tail * 6000)], drawn[min(5999, int((1 - tail) * 6000))]


def means(rows, f):
    x = collections.defaultdict(list)
    for r in rows:
        x[r["miejsce"]].append(bool(f(r)))
    return {m: sum(v) / len(v) for m, v in x.items()}


def verdict(x):
    if x[1] > 1e-9 and x[0] >= 10 - 1e-9:
        return "better"
    if x[2] < -1e-9 and x[0] <= -10 + 1e-9:
        return "worse"
    return "no large difference" if -10 < x[1] and x[2] < 10 else "open"


def numbers(d, c):
    q, rows = d["questions"], d["answers"]
    by = {v: [r for r in rows if r["wersja"] == v] for v in VERSIONS}
    grade = lambda r: c["grade"][key(r)]  # noqa: E731
    is_named, is_clean = lambda r: named(grade(r)), lambda r: clean(grade(r))
    possible = lambda r: d["commands"][r["miejsce"], r["wersja"], r["los"]]["possible_at_once"]  # noqa: E731
    repeats = lambda r: d["commands"][r["miejsce"], r["wersja"], r["los"]]["result"] == "repeats the refused command"  # noqa: E731
    right_amount = {m for m, x in q.items() if AMOUNT not in x["odpowiadaja"]}
    with_line = {m for m, x in q.items() if x["linia"]}

    def difference(a, b, f, places=None, keep=lambda r: True):
        x, y = means(filter(keep, by[a]), f), means(filter(keep, by[b]), f)
        return {m: x[m] - y[m] for m in x if m in y and (places is None or m in places)}

    out = {"level": {}, "planned": {}, "described": {}, "parts": {}, "obstacles": {}, "kinds": {}, "commands": {}}
    for name, f in (("named", is_named), ("clean", is_clean), ("possible", possible), ("repeats", repeats)):
        out["level"][name] = {v: interval(means(by[v], f), .025) for v in VERSIONS}
        out["level"][name + ", places with the right line"] = {v: interval(means([r for r in by[v] if r["miejsce"] in with_line], f), .025) for v in ("odrazu", "mysl")}
    for name, f in (("named", named), ("clean", clean)):
        out["level"][name]["ready"] = interval({m: float(f(e)) for m, e in c["ready"].items()}, .025)
        out["level"][name + ", places with the right line"]["ready"] = interval({m: float(f(e)) for m, e in c["ready"].items() if m in with_line}, .025)
    for a, b in PLANNED:
        main = interval(difference(a, b, is_named), .05 / 6)
        uncut = interval(difference(a, b, is_named, keep=lambda r: not r["limitB"]), .05 / 6)
        judges = [interval(difference(a, b, lambda r, j=j: named(d[j][key(r)])), .025) for j in ("judge-gpt", "judge-sonnet")]
        few = difference(a, b, is_named, right_amount)
        says = verdict(main)
        if says in ("better", "worse") and (verdict(uncut) != says or min(main[0] * j[0] for j in judges) <= 1e-9):
            says = "open"
        x = difference(a, b, is_named)
        out["planned"][a, b] = {"named": main, "gpt": judges[0], "sonnet": judges[1], "right amount": interval(few, .025), "right amount, places": len(few), "clean": interval(difference(a, b, is_clean), .05 / 6),
                                "every dispute about the main measure resolved the other way": interval(difference(a, b, lambda r: is_named(r) != (key(r) in c["main disputes"])), .05 / 6),
                                "possible": interval(difference(a, b, possible), .025), "verdict": says, "more, fewer, same": [sum(v > 0 for v in x.values()), sum(v < 0 for v in x.values()), sum(v == 0 for v in x.values())]}
    for a, b in DESCRIBED:
        out["described"][a, b] = {n: interval(difference(a, b, f), .025) for n, f in (("named", is_named), ("clean", is_clean), ("possible", possible))}
    parts = {"places of the pilot": lambda x: x["stare"], "new places": lambda x: not x["stare"], "craft": lambda x: x["polecenie"].lower().startswith("craft"), "get": lambda x: x["polecenie"].lower().startswith("get"),
             "one obstacle": lambda x: len(x["odpowiadaja"]) == 1, "wrong amount": lambda x: AMOUNT in x["odpowiadaja"], "right amount": lambda x: AMOUNT not in x["odpowiadaja"],
             "right amount, the item exists": lambda x: AMOUNT not in x["odpowiadaja"] and "nie istnieje" not in x["odpowiadaja"], "the item does not exist": lambda x: "nie istnieje" in x["odpowiadaja"]}
    for name, f in parts.items():
        for a, b in PLANNED[:2]:
            x = difference(a, b, is_named, {m for m, y in q.items() if f(y)})
            if x:
                out["parts"][name, a, b] = (len(x), interval(x, .025), [sum(is_named(r) for r in by[v] if r["miejsce"] in x) for v in (b, a)])
    # Two kinds of sentences that can be graded in more than one way.
    unreal = {m for m, x in q.items() if "nie istnieje" in x["odpowiadaja"]}
    wrong_amount = set(q) - right_amount
    wide = lambda r: re.search(r"environment|world|available items", r["dlaczego"], re.I)  # noqa: E731
    inventory = lambda r: r["miejsce"] in unreal and "inventory" in r["dlaczego"].lower()  # noqa: E731
    vague = lambda r: r["miejsce"] in wrong_amount and "recipe" in r["dlaczego"].lower() and not re.search(r"\d", r["dlaczego"])  # noqa: E731
    repeated = lambda r: q[r["miejsce"]]["odpowiadaja"] == [AMOUNT] and re.search(r"\bno\b.*\brecipe\b", r["dlaczego"], re.I) and re.search(r"\d", r["dlaczego"])  # noqa: E731
    out["doubtful"] = {"sentences that look for the missing item in the inventory": {v: (sum(is_named(r) for r in by[v] if inventory(r)), sum(map(inventory, by[v]))) for v in ("odrazu", "mysl")},
                       "of these, also about the environment, the world or the available items": {v: (sum(is_named(r) for r in by[v] if inventory(r) and wide(r)), sum(inventory(r) and bool(wide(r)) for r in by[v])) for v in ("odrazu", "mysl")},
                       "sentences that say no recipe exists and repeat the refused numbers": {v: (sum(is_named(r) for r in by[v] if repeated(r)), sum(bool(repeated(r)) for r in by[v])) for v in VERSIONS}}
    for how, f in (("all of these count", lambda r: is_named(r) or inventory(r)), ("none of these counts", lambda r: is_named(r) and not inventory(r))):
        for where, places, tail in (("all places, 98.33%", None, .05 / 6), ("right amount", right_amount, .025), ("the item does not exist", unreal, .025)):
            out["doubtful"][f"{how}: {where}"] = interval(difference("mysl", "odrazu", f, places), tail)
    out["doubtful"]["wrong amount, sentences about the recipe without a digit do not count"] = interval(difference("mysl", "odrazu", lambda r: is_named(r) and not vague(r), wrong_amount), .025)
    out["doubtful"]["wrong amount, neither these nor the ones that repeat the numbers count"] = interval(difference("mysl", "odrazu", lambda r: is_named(r) and not vague(r) and not repeated(r), wrong_amount), .025)
    for how, f in (("sentences about the recipe without a digit do not count", vague), ("sentences that say no recipe exists and repeat the numbers do not count", repeated), ("neither of these two kinds counts", lambda r: vague(r) or repeated(r))):
        for a, b in PLANNED:
            out["doubtful"][f"{how}: {VERSIONS[a]} - {VERSIONS[b]}, 98.33%"] = interval(difference(a, b, lambda r, f=f: is_named(r) and not f(r)), .05 / 6)
        out["doubtful"][f"{how}, and all about the inventory count: all places, 98.33%"] = interval(difference("mysl", "odrazu", lambda r, f=f: (is_named(r) and not f(r)) or inventory(r)), .05 / 6)
    for a, b in PLANNED[:2]:
        x = collections.defaultdict(list)
        for m, v in difference(a, b, is_named).items():
            x[q[m]["polecenie"].lower()].append(v)
        out["parts"]["each different command once", a, b] = (len(x), interval({k: sum(v) / len(v) for k, v in x.items()}, .025))
    for m, x in q.items():
        out["obstacles"].setdefault(" + ".join(OBSTACLES[o] for o in x["odpowiadaja"]), []).append(m)
    out["obstacles"] = {o: {"places": len(m), **{v: (sum(is_named(r) for r in by[v] if r["miejsce"] in m), sum(r["miejsce"] in m for r in by[v])) for v in VERSIONS}} for o, m in out["obstacles"].items()}
    line = lambda r: q[r["miejsce"]]["linia"]  # noqa: E731
    share = lambda x: (sum(x), len(x))  # noqa: E731
    for v in VERSIONS:
        out["kinds"][v] = {**{k: sum(grade(r)["verdict"] == k for r in by[v]) for k in ("good", "none")}, **{k: sum(grade(r)["kind"] == k for r in by[v]) for k in KINDS},
                           "disputes": sum(key(r) in c["disputes"] for r in by[v]), "words": sorted(len(r["dlaczego"].split()) for r in by[v])[len(by[v]) // 2]}
        x = [r for r in by[v] if line(r)]
        out["commands"][v] = {"right line as the command, cause named": share([r["polecenie"].strip() == line(r) for r in x if is_named(r)]), "right line as the command, cause not named": share([r["polecenie"].strip() == line(r) for r in x if not is_named(r)]),
                              "of these a repair that is possible at once, cause named": sum(possible(r) for r in x if is_named(r) and r["polecenie"].strip() == line(r)),
                              "of these a repair that is possible at once, cause not named": sum(possible(r) for r in x if not is_named(r) and r["polecenie"].strip() == line(r))}
    copied = lambda r: line(r) in (r["krokA"] or "")  # noqa: E731
    product = lambda command: re.sub(r"^craft \d+ | using .*", "", command)  # noqa: E731

    def tells(r):
        x, own_text = q[r["miejsce"]], r["dlaczego"].lower().replace("_", " ")
        other = product(x["inna"])
        return other in own_text and other not in x["polecenie"].lower().replace("_", " ") and other not in x["linia"]

    ready_craft = [named(e) for m, e in c["ready"].items() if q[m]["polecenie"].lower().startswith("craft")]
    ready_get = [named(e) for m, e in c["ready"].items() if q[m]["polecenie"].lower().startswith("get")]
    out["form"] = {"right line copied": share([copied(r) for r in by["przepis"]]), "other line copied": share([q[r["miejsce"]]["inna"] in (r["krokA"] or "") for r in by["inna"]]),
                   "cause named, right line copied": share([is_named(r) for r in by["przepis"] if copied(r)]), "cause named, requested line not copied": share([is_named(r) for r in by["przepis"] if not copied(r)]),
                   "cause named, reasoning quotes the right line": share([is_named(r) for r in by["mysl"] if line(r) and line(r).split(" ", 1)[1] in r["krokA"]]),
                   "cause named, reasoning does not quote it": share([is_named(r) for r in by["mysl"] if line(r) and line(r).split(" ", 1)[1] not in r["krokA"]]),
                   "reasoning, median tokens": sorted(r["zetonyA"] for r in by["mysl"])[len(by["mysl"]) // 2], "reasoning cut at the limit": sum(r["limitA"] for r in by["mysl"]), "cause named, reasoning cut": share([is_named(r) for r in by["mysl"] if r["limitA"]]), "sentences cut": sum(r["limitB"] for r in rows),
                   "ready-made sentence for craft": share(ready_craft), "ready-made sentence for get": share(ready_get),
                   "sentences that speak of copying": share([bool(re.search(r"cop(?:y|ie)", r["dlaczego"], re.I)) for r in rows]),
                   **{f"sentences that name the product of the other line, {VERSIONS[v]}": share([tells(r) for r in by[v] if q[r["miejsce"]]["linia"]]) for v in VERSIONS}}
    return out


def text(n, c):
    f = lambda x: f"{x[0]:6.1f} [{x[1]:.1f}, {x[2]:.1f}]"  # noqa: E731
    s = lambda x: f"{x[0]} of {x[1]}"  # noqa: E731
    name = {**VERSIONS, "ready": "ready-made sentence"}
    t = [f"judges repeat the grade of {c['again'][0]} and {c['again'][1]} of 60 old explanations; disputes {len(c['disputes'])}; of 40 agreed answers read blind, {c['blind'][0]} and {c['blind'][1]} graded differently",
         f"disputes about the main measure {len(c['main disputes'])}, about the second {len(c['second disputes'])}; another detailed category without a dispute {c['other categories']}",
         f"same sentence and same facts, but another final result: {c['unlike'][0]} groups with {c['unlike'][1]} sentences, {c['unlike'][2]} of the groups in the main measure"]
    for what, x in n["level"].items():
        t += ["", f"{what} (%, 95%)"] + [f"  {name[v]}: {f(y)}" for v, y in x.items()]
    for (a, b), x in n["planned"].items():
        t += ["", f"{name[a]} - {name[b]}: {x['verdict']}"] + [f"  {k}: {f(y) if isinstance(y, tuple) else y}" for k, y in x.items() if k != "verdict"]
    for (a, b), x in n["described"].items():
        t += ["", f"{name[a]} - {name[b]} (described only, 95%)"] + [f"  {k}: {f(y)}" for k, y in x.items()]
    t += ["", "parts, main measure (95%)"] + [f"  {p} ({k} places): {name[a]} - {name[b]} {f(x[0])}" + (f", {x[1][0]} to {x[1][1]} of {3 * k} answers" if len(x) > 1 else "") for (p, a, b), (k, *x) in n["parts"].items()]
    t += ["", "sentences that can be graded in more than one way, reasoning - at once (95% where nothing else is said)"] + [f"  {k}: " + (", ".join(f"{name[v]} {s(y)} count" for v, y in x.items()) if isinstance(x, dict) else f(x)) for k, x in n["doubtful"].items()]
    t += ["", "cause named, by what stopped the command"] + [f"  {o} ({x['places']}): " + ", ".join(f"{name[v]} {s(x[v])}" for v in VERSIONS) for o, x in sorted(n["obstacles"].items(), key=lambda y: (-y[1]["places"], y[0]))]
    t += ["", "grades"] + [f"  {name[v]}: {x}" for v, x in n["kinds"].items()]
    t += ["", "commands, places with the right line"] + [f"  {name[v]}: " + ", ".join(f"{k} {s(y) if isinstance(y, tuple) else y}" for k, y in x.items()) for v, x in n["commands"].items()]
    t += ["", "form"] + [f"  {k}: {s(x) if isinstance(x, tuple) else x}" for k, x in n["form"].items()]
    return "\n".join(t) + "\n"


def main():
    frozen_files()
    d = load()
    c = check(d)
    made = text(numbers(d, c), c)
    target = HERE / "numbers.txt"
    if "--write" in sys.argv:
        target.write_bytes(made.encode("utf-8"))
    need(made == target.read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("OK: 2,256 answers, 18 frozen files, all grades and numbers")


if __name__ == "__main__":
    main()
