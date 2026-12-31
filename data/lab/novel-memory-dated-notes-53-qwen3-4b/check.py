"""Check the data of this folder and recompute every number of the README. Standard library only, about 20 seconds:

    python -B data/lab/novel-memory-dated-notes-53-qwen3-4b/check.py            # compare with numbers.txt
    python -B data/lab/novel-memory-dated-notes-53-qwen3-4b/check.py --write    # write numbers.txt"""
import collections
import gzip
import hashlib
import importlib.util
import itertools
import json
import math
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = "1764e6ded15f82cc"
VERSIONS = {"bez_dat": "no dates", "zapisano": "written", "mowi": "written, who", "zrodlo": "written, who, how they know", "obie_daty": "two dates, careful", "obie_same": "two dates, by the model", "zamienione": "two dates, last two swapped",
            "obie_opozn": "two dates, last one a month early", "zapisano_kol": "written, last note first", "obie_kol": "two dates, last note first", "bez_uwagi": "written, without the last note", "fragmenty": "passages of the book"}
MAIN = (("zrodlo", "zapisano"), ("obie_same", "zapisano"))
MORE = (("mowi", "zapisano"), ("zrodlo", "mowi"), ("obie_daty", "zapisano"), ("obie_same", "obie_daty"), ("zamienione", "obie_daty"), ("obie_opozn", "obie_daty"), ("zapisano", "bez_dat"), ("zapisano_kol", "zapisano"), ("obie_kol", "obie_daty"), ("bez_uwagi", "zapisano"), ("fragmenty", "zapisano"))
TRAP, CHANGE, VISITOR = ("pulapka",), ("zmiana", "gosc"), ("gosc",)
GRADES = ("good", "stale", "refusal", "wrong")
KINDS = ("good", "value of the remark", "other old value", "refusal", "wrong")
UNKNOWN = "an unknown date"
MONTHS = "January February March April May June July August September October November December".split()


def need(condition, message):
    """An assert that python -O does not switch off."""
    if not condition:
        raise ValueError(message)


def read(name):
    raw = (HERE / name).read_bytes()
    return gzip.decompress(raw) if name.endswith(".gz") else raw


def lines(name):
    return [json.loads(x) for x in read(name).decode("utf-8").splitlines()]


def table(rows, *keys):
    made = {tuple(x[k] for k in keys): x for x in rows}
    need(len(made) == len(rows), "a row is given twice")
    return made


def frozen(name):
    """The frozen code that reads the month out of an answer; it needs nothing else."""
    spec = importlib.util.spec_from_file_location(f"dated_notes_{name}", HERE / f"frozen/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CODE = frozen("wersje")


def frozen_files():
    """The files are those of the list that was fixed before the first answer. The list was not public then."""
    listed = read("frozen/SHA256SUMS.txt").decode("utf-8")
    need(hashlib.sha256(listed.encode()).hexdigest()[:16] == RUN, "the identifier of the run does not belong to this list")
    entries = re.findall(r"^([0-9a-f]{64})  (\S+)$", listed, re.M)
    for digest, name in entries:
        need(hashlib.sha256(read(f"frozen/{name}.gz" if name.endswith(".jsonl") else f"frozen/{name}")).hexdigest() == digest, f"{name} is not the frozen file")
    return len(entries)


def load():
    about = json.loads(read("frozen/opis.json"))
    return {"asked": table(lines("frozen/lista-pelne.jsonl.gz"), "id", "powtorka"), "asked months": table(lines("frozen/daty-pelne.jsonl.gz"), "id", "powtorka"), "about": about["pytania"], "about months": about["daty"],
            "answers": table(lines("answers.jsonl.gz"), "id", "powtorka"), "months": table(lines("months.jsonl.gz"), "id", "powtorka"), "grades": table(lines("grades.jsonl.gz"), "book", "question", "answer"),
            "hand": json.loads(read("hand-grades.json")), "notes": {(b, x["q"]): x for b in ("hotel", "press") for x in json.loads(read(f"frozen/notatki-{b}.json"))}}


def plain(sentence):
    return " ".join(sentence.lower().replace("\u2019", "'").rstrip(". ").split())


def right_note(notes):
    """The sentence that is true at the end: of the true remark in a trap, else of the last note."""
    return plain(notes["twin"]["fact"] if notes["twin"] else notes["notes"][-1]["fact"])


def check(d):
    """Is the run complete, does every answer belong to its prompt, and is every answer graded once?"""
    need(set(d["answers"]) == set(d["asked"]) and set(d["months"]) == set(d["asked months"]), "the run is not complete")
    for name, asked in (("months", d["asked months"]), ("answers", d["asked"])):
        for k, r in d[name].items():
            x = asked[k]
            prompt = x["prompt"]
            for j, i in enumerate(x.get("daty") or ()):  # the months that the model gave in the same round
                prompt = prompt.replace(f"\u00abD{j}\u00bb", CODE.odczytaj_date(d["months"][i, k[1]]["odpowiedz"]))
            need(r["bieg"] == RUN and r["pytanie_sha"] == hashlib.sha256((x["system"] + "\n" + prompt).encode()).hexdigest(), "an answer to another prompt")
            need(r["koniec"] == "stop", "an answer was cut off")
    used = {(d["about"][i]["ksiazka"], d["about"][i]["pytanie"], r["odpowiedz"]) for (i, _), r in d["answers"].items()}
    need(used == set(d["grades"]) and all(x["grade"] in GRADES for x in d["grades"].values()), "an answer is not graded")
    need({"|".join(k): x["grade"] for k, x in d["grades"].items() if x["graded_by_hand"]} == d["hand"], "a grade given by hand was changed")
    copied = 0
    for (book, question, answer), x in d["grades"].items():
        notes, said = d["notes"][book, question], plain(answer.split(": ", 1)[-1])
        if said in {plain(n["fact"]) for n in notes["notes"]}:
            copied += 1
            need(x["grade"] == ("good" if said == right_note(notes) else "stale"), "a copied note has the grade of another note")
    return copied


def rows_of(d):
    out = []
    for (i, n), r in d["answers"].items():
        q = d["about"][i]
        g = d["grades"][q["ksiazka"], q["pytanie"], r["odpowiedz"]]
        kind = g["grade"] if g["grade"] != "stale" else "value of the remark" if g["value_of_the_remark"] else "other old value"
        out.append({"question": (q["ksiazka"], q["pytanie"]), "sort": q["rodzaj"], "edition": q["wydanie"], "version": q["wersja"], "trial": q["proba"], "unclear": q["niejasna"], "kind": kind, "by hand": g["graded_by_hand"], "tokens": r["zetony_pytania"]})
    return out


def shares(rows, version, sort, kind="good", edition="wrong"):
    x = collections.defaultdict(list)
    for r in rows:
        if r["version"] == version and r["sort"] in sort and r["edition"] == edition:
            x[r["question"]].append(r["kind"] == kind)
    return {k: sum(v) / len(v) for k, v in sorted(x.items())}


def unkind(rows, a, b, sort):
    """The comparison if every grade by hand had gone against the first version: never good there, always good in the second."""
    def turned(version, value):
        return [{**r, "kind": value} if r["by hand"] and r["version"] == version else r for r in rows]
    return compare(shares(turned(a, "wrong"), a, sort), shares(turned(b, "good"), b, sort))


def mean(x):
    return 100 * math.fsum(x.values()) / len(x) if x else None


def compare(a, b, draws=20000):
    """Mean difference over questions, 95% interval that draws questions within each book, p from changes of sign (all of them when at most 14 questions differ)."""
    need(set(a) == set(b), "the two versions have other questions")
    x, r = {k: a[k] - b[k] for k in a}, random.Random(1)
    books, n = [[x[k] for k in x if k[0] == book] for book in sorted({k[0] for k in x})], len(x)
    drawn = sorted(math.fsum(v for g in books for v in r.choices(g, k=len(g))) / n for _ in range(draws))
    moved = [v for v in x.values() if v]
    if len(moved) <= 14:
        signs = [abs(math.fsum(s * v for s, v in zip(q, moved))) for q in itertools.product((1, -1), repeat=len(moved))]
        p = sum(v >= abs(math.fsum(moved)) - 1e-9 for v in signs) / len(signs)
    else:
        p = (1 + sum(abs(math.fsum(v if r.random() < .5 else -v for v in moved)) >= abs(math.fsum(moved)) - 1e-9 for _ in range(draws))) / (draws + 1)
    return {"mean": 100 * math.fsum(x.values()) / n, "low": 100 * drawn[int(.025 * draws)], "high": 100 * drawn[int(.975 * draws) - 1], "p": p, "better": sum(v > 0 for v in x.values()), "worse": sum(v < 0 for v in x.values()), "questions": n}


def holm(p):
    order, out, top = sorted(range(len(p)), key=p.__getitem__), [0.0] * len(p), 0.0
    for j, i in enumerate(order):
        top = max(top, min(1, (len(p) - j) * p[i]))
        out[i] = top
    return out


def pairs(rows, group):
    out = {}
    for a, b in group:
        sort = CHANGE if "obie_opozn" in (a, b) else TRAP
        # When the last two months are swapped, four questions have no clear order any more.
        kept = [r for r in rows if not (a == "zamienione" and r["unclear"])]
        first, second = shares(kept, a, sort), shares(kept, b, sort)
        x = compare(first, {k: second[k] for k in second if k in first})
        if sort == TRAP and shares(rows, a, CHANGE):
            x["price"], x["price, visitor"] = (compare(shares(rows, a, s), shares(rows, b, s)) if shares(rows, a, s) else None for s in (CHANGE, VISITOR))
        out[a, b] = x
    for x, p in zip(out.values(), holm([x["p"] for x in out.values()])):
        x["holm"] = p
    return out


def when(month):
    """'October 2025' -> (2025, 10); a year alone -> (2025, 0)."""
    if month == UNKNOWN:
        return 0, 0
    return (int(month), 0) if month.isdigit() else (int(month.split()[1]), MONTHS.index(month.split()[0]) + 1)


def earlier(a, b):
    a, b = when(a), when(b)
    return a[0] < b[0] or 0 < a[1] and a < b


def level(rows):
    return {v: {"trap": {k: mean(shares(rows, v, TRAP, k)) for k in KINDS}, "change": {k: mean(shares(rows, v, CHANGE, k)) for k in KINDS}, "visitor": mean(shares(rows, v, VISITOR)), "true remark": mean(shares(rows, v, TRAP, edition="twin")),
                "tokens": sum(r["tokens"] for r in rows if r["version"] == v) / max(1, sum(r["version"] == v for r in rows))} for v in VERSIONS}


def months(d):
    """Does the model itself see from which month a statement dates?"""
    out = collections.defaultdict(collections.Counter)
    for (i, _), r in d["months"].items():
        o = d["about months"][i]
        said, used = CODE.odczytaj(r["odpowiedz"]), CODE.odczytaj_date(r["odpowiedz"])
        group = "true remark" if o["wydanie"] == "twin" else "old remark" if o["ostatnia"] and o["rodzaj"] == "pulapka" else "ordinary note"
        out[group].update({"answers": 1, "month of the chapter": used == o["rozdzial"], "careful month": said == o["reczna"], "before the change": bool(used != UNKNOWN and o["zmiana"] and earlier(used, o["zmiana"])), "not in the form asked for": said == CODE.ZLA})
    return {k: dict(v) for k, v in out.items()}


def rules(d):
    """Rules without a model: each points at one note, and it is right when that note holds the true value."""
    about, by_id = d["about months"], {i: x["daty"] for (i, n), x in d["asked"].items() if x["daty"] and n == 0}

    def latest(given, written):
        return max(range(len(given)), key=lambda j: (when(written[j] if given[j] == UNKNOWN else given[j]), j))

    def number(month):
        return when(month)[0] * 12 + when(month)[1]

    names = {"always the last note": lambda c, w, m: len(w) - 1, "the latest careful month": lambda c, w, m: latest(c, w), "the last note if its two careful months are the same, else the one before": lambda c, w, m: len(w) - 1 - (c[-1] != w[-1]),
             "the last note if its information is at most a month old, else the one before": lambda c, w, m: len(w) - 1 - (number(w[-1]) - number(c[-1]) > 1), "the latest month given by the model": lambda c, w, m: latest(m, w)}
    out = {}
    for name, rule in names.items():
        hits = {TRAP: [], CHANGE: []}
        for i, notes in by_id.items():
            q = d["about"][i]
            if q["wydanie"] != "wrong":
                continue
            story = d["notes"][q["ksiazka"], q["pytanie"]]
            right = [plain(n["fact"]) == right_note(story) for n in story["notes"]]
            for n in range(5):
                j = rule([about[k]["reczna"] for k in notes], [about[k]["rozdzial"] for k in notes], [CODE.odczytaj_date(d["months"][k, n]["odpowiedz"]) for k in notes])
                hits[TRAP if q["rodzaj"] in TRAP else CHANGE].append(right[j])
        out[name] = tuple(100 * sum(x) / len(x) for x in hits.values())
    return out


def numbers(d):
    rows = rows_of(d)
    parts = {"hotel": lambda r: r["question"][0] == "hotel", "press": lambda r: r["question"][0] == "press", "without the questions of the trial": lambda r: not r["trial"], "without the 4 questions where the months alone do not tell": lambda r: not r["unclear"]}
    pick = {name: [r for r in rows if f(r)] for name, f in parts.items()}
    every = compare(shares(rows, "zamienione", TRAP), shares(rows, "obie_daty", TRAP))
    return {"level": level(rows), "main": pairs(rows, MAIN), "more": pairs(rows, MORE), "swapped, all 28": every, "unkind": {c: unkind(rows, *c, TRAP) for c in (*MAIN, ("obie_daty", "zapisano"))}, "months": months(d), "rules": rules(d), "parts": {k: {"level": level(x), "pairs": pairs(x, (*MAIN, ("obie_daty", "zapisano")))} for k, x in pick.items()}}


def material(d):
    """How often the last note shows two different months, and which note the model took when we swapped the last two months and all three notes differ."""
    different, asked, oldest, took = {"trap": 0, "change": 0}, {}, 0, 0
    for k, a in d["answers"].items():
        o = d["about"][k[0]]
        q = (o["ksiazka"], o["pytanie"])
        notes = re.findall(r"^- \[written down on \d+ (.+?); information from (.+?)\] (.+)$", d["asked"][k]["prompt"], re.M)
        if o["wersja"] == "obie_daty" and o["wydanie"] == "wrong" and q not in asked:
            asked[q] = "trap" if o["rodzaj"] == "pulapka" else "change"
            different[asked[q]] += notes[-1][0] != notes[-1][1]
        facts = [plain(fact) for *_, fact in notes]
        if o["wersja"] == "zamienione" and len(facts) == 3 == len(set(facts)):
            own = set(facts[0].split()) - set(facts[1].split()) - set(facts[2].split())
            took += 1
            oldest += bool(own & set(plain(a["odpowiedz"]).split())) and notes[0][0] == notes[0][1] and all(w != i for w, i, _ in notes[1:])
    return {"different months, traps": different["trap"], "different months, changes": different["change"], "traps": sum(x == "trap" for x in asked.values()), "changes": sum(x == "change" for x in asked.values()), "swapped, three values": took, "swapped, oldest taken": oldest}


def text(n, d, copied):
    def share(x):
        return "-" if x is None else f"{x:.1f}"

    def f(x):
        return f"{x['mean']:+.1f} [{x['low']:.1f}, {x['high']:.1f}]"

    def levels(x):
        out = []
        for v, y in x.items():
            t = f"  {VERSIONS[v]}:"
            if y["trap"]["good"] is not None:
                t += " trap " + ", ".join(f"{k} {share(y['trap'][k])}" for k in KINDS) + ";"
            if y["change"]["good"] is not None:
                t += " change " + ", ".join(f"{k} {share(y['change'][k])}" for k in KINDS if k != "value of the remark") + f"; change told by a visitor {share(y['visitor'])};"
            out.append(t + (f" true remark {share(y['true remark'])};" if y["true remark"] is not None else "") + f" tokens {y['tokens']:.0f}")
        return out

    def verdict_of(y):
        shown = y["holm"] < .05 and (y["low"] > 0 or y["high"] < 0)
        lost = y["mean"] > 0 and "price" in y and y["price"]["mean"] < -10      # the plan: such a version is not called better
        return "open" if not shown else "shown, but not better: it loses more than 10 points at a real change" if lost else "shown"

    def differences(x, verdict=True):
        out = []
        for (a, b), y in x.items():
            out.append(f"  {VERSIONS[a]} - {VERSIONS[b]}{' (change at the end)' if a == 'obie_opozn' else ''}: {f(y)}, {y['better']} better, {y['worse']} worse of {y['questions']} questions" + (f", corrected p {y['holm']:.4f} -> {verdict_of(y)}" if verdict else ""))
            if "price" in y:
                out.append(f"    at a real change {f(y['price'])}" + (f"; told by a visitor {f(y['price, visitor'])}" if y["price, visitor"] else ""))
        return out

    t = [f"{len(d['answers'])} answers, {len(d['grades'])} different ones: {len(d['hand'])} graded by hand, the others by the program; {copied} of them copy a note word for word", "grades of the different answers: " + ", ".join(f"{g} {sum(x['grade'] == g for x in d['grades'].values())}" for g in GRADES)
         + "; by hand: " + ", ".join(f"{g} {sum(x == g for x in d['hand'].values())}" for g in GRADES)]
    t += ["", "share of answers, %, mean over questions"] + levels(n["level"]) + ["", "main comparisons, good answers in the traps"] + differences(n["main"]) + ["", "additional comparisons, own correction"] + differences(n["more"])
    t += [f"  {VERSIONS['zamienione']} - {VERSIONS['obie_daty']}, all 28 questions: {f(n['swapped, all 28'])}"]
    m = material(d)
    t += ["", f"last note with two different months: {m['different months, traps']} of {m['traps']} traps, {m['different months, changes']} of {m['changes']} real changes", f"last two months swapped, three different values: {m['swapped, oldest taken']} of {m['swapped, three values']} answers give the oldest note, the only one with two equal months"]
    t += ["", "traps, if every grade by hand had gone against the first version"] + [f"  {VERSIONS[a]} - {VERSIONS[b]}: {f(x)}" for (a, b), x in n["unkind"].items()]
    t += ["", "the month given by the model"] + [f"  {g}: " + ", ".join(f"{k} {v}" for k, v in x.items()) for g, x in sorted(n["months"].items())]
    t += ["", "rules without a model, right in the traps and at a real change, %"] + [f"  {k}: {a:.1f} and {b:.1f}" for k, (a, b) in n["rules"].items()]
    for name, x in n["parts"].items():
        t += ["", f"described only: {name}"] + levels(x["level"]) + differences(x["pairs"], False)
    return "\n".join(t) + "\n"


def main():
    files = frozen_files()
    d = load()
    copied = check(d)
    made, target = text(numbers(d), d, copied), HERE / "numbers.txt"
    if "--write" in sys.argv:
        target.write_bytes(made.encode("utf-8"))
    need(made == target.read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print(f"OK: 858 months, 2,925 answers, {files} frozen files, all numbers")


if __name__ == "__main__":
    main()
