"""Mechanical derivation of the ``type_rule`` arm of ALFWORLD-API-HAIKU-RULE-V1: one procedure description per task type,
derived by code from the V6 expert bank (``instr/data/bank.jsonl``, the bank retrieved_task shows) and frozen in
``rule/type_rules.json`` (sha256 pinned in ``rule_arms.RULES_SHA256`` and in the envelope) before any episode.

Derivation (no model, no hand-written rule text; the only fixed text is the symbol legend and the two line heads):
1. Every walkthrough action is parsed (``go to X``, ``open X``, ``close X``, ``take o from X``, ``move o to X``,
   ``heat|cool|clean o with X``, ``use X``) and written with symbols by the role of its argument:
   - the object of take / move / heat / cool / clean -> ``O``;
   - the receptacle of take -> ``P`` (where O is found), of move -> ``R`` (where O must end up), of heat / cool /
     clean -> ``T`` (the appliance used on O), of use -> ``L`` (the light);
   - ``go to X`` / ``open X`` / ``close X`` take the symbol of the next action that is not a go / open / close, when that
     action names the same receptacle X; before ``use``: ``S`` (the place where the light stands); otherwise ``Q``
     (another place).
   Revision of 9.12 (coordinator, before any episode): a receptacle symbol other than ``O`` whose receptacle class is
   the SAME in at least ``THRESHOLD`` (80%) of the type's walkthroughs is a constant convention of the environment for
   that type (e.g. the microwave for heat), not a fact about one game: it is written by its name instead of the symbol
   (``names``: the class, its walkthrough count and share for every symbol, computed here and stored in the rules file).
   The game-dependent places (P, R, Q, S) stay symbols unless they pass the same threshold.
2. A step is (symbolic action, k-th occurrence in the walkthrough), so pick_two's second take is its own step.
3. The rule of a type keeps the steps present in at least ``THRESHOLD`` (80%) of that type's bank walkthroughs, in
   the order of their median position (ties: mean position, then the text).
4. The task wording: every bank goal of the type with the family's object word -> ``O`` and the family's receptacle
   word -> ``R`` (``L`` when that receptacle is the walkthrough's light); every wording seen is listed (most frequent
   first). The same wordings classify a goal at run time (``classify``): the goal must match the wording of exactly one
   type, slots being single words (ALFWorld goal words). The task type thus comes from the goal text, which retrieval
   also reads; the task id is never used.
5. The rule item (``render_rule``): a ``Task type:`` line with the wordings, a ``Procedure`` line with the legend of the
   symbols still used, one ``- step`` line per kept step, named symbols replaced by their class name. No object or
   receptacle name of the game vocabulary can appear except the named type constants (``leaked_words`` checks it
   against every class word of the bank and of the unit goals).

    python -X utf8 -m alfworld_api.rule_derive            check rule/type_rules.json = a fresh derivation; print the table
    python -X utf8 -m alfworld_api.rule_derive --write    (before any episode only) write the frozen file; refuses to
                                                          overwrite a different existing file
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK_FILE = ROOT / "instr" / "data" / "bank.jsonl"
GOALS_FILE = ROOT / "instr" / "data" / "unit_goals.json"
RULES_FILE = ROOT / "rule" / "type_rules.json"
SCHEMA = "type-rules/1"
THRESHOLD = 0.8
FROZEN = ("2026-12-09, before any episode of ALFWORLD-API-HAIKU-RULE-V1 (experiment alfworld-api-haiku-rule-v1); "
          "derived only from the V6 expert bank, no Haiku record read")
SYMBOLS = {"O": "the object named in the task", "R": "the receptacle named in the task",
           "L": "the light named in the task", "P": "the place where O is found", "T": "the appliance used on O",
           "S": "the place where the light stands", "Q": "another place"}
SYMBOL_ORDER = ("O", "R", "L", "P", "T", "S", "Q")
NAMEABLE = ("R", "L", "P", "T", "S", "Q")         # every receptacle symbol; O (the object) is never named
GAME_PLACES = ("P", "R", "Q", "S")                # game-dependent places: a problem if one passed the threshold
_RX = {"go": r"^go to (\S+) (\d+)$", "open": r"^open (\S+) (\d+)$", "close": r"^close (\S+) (\d+)$",
       "take": r"^take (\S+) \d+ from (\S+) (\d+)$", "move": r"^move (\S+) \d+ to (\S+) (\d+)$",
       "heat": r"^heat (\S+) \d+ with (\S+) (\d+)$", "cool": r"^cool (\S+) \d+ with (\S+) (\d+)$",
       "clean": r"^clean (\S+) \d+ with (\S+) (\d+)$", "use": r"^use (\S+) (\d+)$"}
ROLE = {"take": "P", "move": "R", "heat": "T", "cool": "T", "clean": "T", "use": "L"}
NAV = ("go", "open", "close")


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse(action: str) -> tuple:
    """(verb, object class or None, receptacle instance 'class n' or None, receptacle class or None)."""
    for verb, rx in _RX.items():
        m = re.match(rx, action.strip())
        if m:
            g = m.groups()
            if verb in NAV or verb == "use":
                return verb, None, f"{g[0]} {g[1]}", g[0]
            return verb, g[0], f"{g[1]} {g[2]}", g[1]
    return "other", None, None, None


def symbolize(actions: list[str]) -> list[tuple[str, str, str]]:
    """(symbolic action, receptacle symbol, receptacle class) per action (rule 1); an action of no known form ->
    ValueError (none in the bank)."""
    p = [parse(a) for a in actions]
    out = []
    for i, (verb, _o, inst, cls) in enumerate(p):
        if verb == "other":
            raise ValueError(f"action of unknown form: {actions[i]!r}")
        if verb in NAV:
            nxt = next((q for q in p[i + 1:] if q[0] not in NAV), None)
            if nxt and nxt[0] == "use":
                s = "S"
            else:
                s = ROLE[nxt[0]] if nxt and nxt[0] in ROLE and nxt[2] == inst else "Q"
            out.append((f"go to {s}" if verb == "go" else f"{verb} {s}", s, cls))
        elif verb == "take":
            out.append(("take O from P", "P", cls))
        elif verb == "move":
            out.append(("move O to R", "R", cls))
        elif verb in ("heat", "cool", "clean"):
            out.append((f"{verb} O with T", "T", cls))
        else:
            out.append(("use L", "L", cls))
    return out


def symbolic_actions(actions: list[str]) -> list[str]:
    return [x[0] for x in symbolize(actions)]


def family(task: str) -> tuple[str, str, str]:
    """(type, object word, receptacle word) of a task id (lower case, as in goals)."""
    parts = task.split("/")[1].split("-")
    return parts[0], parts[1].lower(), parts[3].lower()


def goal_of(obs: str) -> str:
    i = obs.find("Your task is to: ")                      # V6 agent.goal_of
    return obs[i + len("Your task is to: "):].strip().rstrip(".") if i >= 0 else ""


def wording(entry: dict) -> str:
    """The bank goal with the family's object word -> O, receptacle word -> R (L when it is the walkthrough's light)."""
    _, obj, rec = family(entry["task"])
    lights = {parse(s["action"])[3] for s in entry["steps"] if parse(s["action"])[0] == "use"}
    rsym = "L" if rec in lights else "R"
    words = goal_of(entry["initial_observation"]).split()
    return " ".join("O" if w == obj else rsym if w == rec else w for w in words)


def read_bank(path=BANK_FILE) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def derive_type(entries: list[dict]) -> dict:
    n = len(entries)
    count, pos = Counter(), defaultdict(list)
    bound = defaultdict(Counter)                    # symbol -> class -> walkthroughs binding the symbol to the class
    for e in entries:
        seen = Counter()
        classes = defaultdict(set)
        for i, (s, sym, cls) in enumerate(symbolize([x["action"] for x in e["steps"]])):
            seen[s] += 1
            count[(s, seen[s])] += 1
            pos[(s, seen[s])].append(i)
            classes[sym].add(cls)
        for sym, cs in classes.items():
            for c in cs:
                bound[sym][c] += 1
    need = THRESHOLD * n
    table = sorted(({"step": s, "occurrence": k, "walkthroughs": c, "share": round(c / n, 4),
                     "median_position": statistics.median(pos[(s, k)]),
                     "mean_position": round(statistics.fmean(pos[(s, k)]), 4), "kept": c >= need - 1e-9}
                    for (s, k), c in count.items()),
                   key=lambda r: (r["median_position"], r["mean_position"], r["step"], r["occurrence"]))
    words = Counter(wording(e) for e in entries)
    names = {}
    for sym in NAMEABLE:
        if bound[sym]:
            c, k = sorted(bound[sym].items(), key=lambda kv: (-kv[1], kv[0]))[0]
            names[sym] = {"class": c, "walkthroughs": k, "share": round(k / n, 4), "named": k >= need - 1e-9,
                          "classes": dict(sorted(bound[sym].items(), key=lambda kv: (-kv[1], kv[0])))}
    return {"walkthroughs": n, "steps": [r["step"] for r in table if r["kept"]], "step_table": table,
            "wordings": [{"wording": w, "count": c} for w, c in sorted(words.items(), key=lambda kv: (-kv[1], kv[0]))],
            "names": names}


def _named(text: str, rule: dict) -> str:
    for sym, v in rule.get("names", {}).items():
        if v["named"]:
            text = re.sub(rf"\b{sym}\b", v["class"], text)
    return text


def named_classes(rule: dict) -> set[str]:
    return {v["class"] for v in rule.get("names", {}).values() if v["named"]}


def render_rule(rule: dict) -> str:
    steps = [_named(s, rule) for s in rule["steps"]]
    words = [_named(w["wording"], rule) for w in rule["wordings"]]
    text = " ".join(steps + words)
    used = [s for s in SYMBOL_ORDER if re.search(rf"\b{s}\b", text)]
    legend = ", ".join(f"{s} = {SYMBOLS[s]}" for s in used)
    return "\n".join([f"Task type: {' / '.join(words)}.",
                      f"Procedure (the steps common to the expert solutions of this type; {legend}):"]
                     + [f"- {s}" for s in steps])


def _pattern(w: str) -> re.Pattern:
    return re.compile("^" + " ".join(r"(\S+)" if t in SYMBOLS else re.escape(t) for t in w.split()) + "$")


def classify(goal: str, rules: dict) -> str | None:
    """The type whose wording the goal matches (exactly one type, else None)."""
    g = " ".join(goal.strip().rstrip(".").split())
    hits = {t for t, r in rules.items() for w in r["wordings"] if _pattern(w["wording"]).match(g)}
    return hits.pop() if len(hits) == 1 else None


def vocabulary(bank: list[dict], goals: dict | None = None) -> set[str]:
    """Every object / receptacle class word of the game vocabulary seen in the bank (actions, room lists, family names)
    and in the unit goals' family names."""
    voc = set()
    for e in bank:
        for s in e["steps"]:
            _, o, _, c = parse(s["action"])
            voc |= {x for x in (o, c) if x}
        voc |= set(re.findall(r"\ban? ([a-z]+) \d+", e["initial_observation"]))
        _, o, r = family(e["task"])
        voc |= {o, r}
    for t in goals or {}:
        _, o, r = family(t)
        voc |= {o, r}
    return voc


def leaked_words(text: str, voc: set[str]) -> list[str]:
    return sorted({w for w in re.findall(r"[a-z]+", text.lower()) if w in voc})


def build(bank_path=BANK_FILE, goals_path=GOALS_FILE) -> dict:
    bank = read_bank(bank_path)
    by_type = defaultdict(list)
    for e in bank:
        by_type[e["type"]].append(e)
    types = {}
    for t in sorted(by_type):
        r = derive_type(by_type[t])
        r["text"] = render_rule(r)
        types[t] = r
    goals = json.loads(Path(goals_path).read_text(encoding="utf-8"))
    voc = vocabulary(bank, goals)
    rules = {t: {"wordings": r["wordings"]} for t, r in types.items()}
    bank_cls = {e["task"]: classify(goal_of(e["initial_observation"]), rules) == e["type"] for e in bank}
    unit_cls = {t: classify(g, rules) == family(t)[0] for t, g in goals.items()}
    return {
        "schema": SCHEMA, "frozen": FROZEN, "threshold": THRESHOLD,
        "source": {"bank_file": BANK_FILE.relative_to(ROOT).as_posix(), "bank_sha256": sha256(bank_path),
                   "bank_walkthroughs": len(bank), "derived_by": "alfworld_api/rule_derive.py",
                   "derived_by_sha256": sha256(Path(__file__)),
                   "goals_file": GOALS_FILE.relative_to(ROOT).as_posix(), "goals_sha256": sha256(goals_path)},
        "symbols": SYMBOLS,
        "checks": {"bank_goals_classified": sum(bank_cls.values()), "bank_goals": len(bank_cls),
                   "unit_goals_classified": sum(unit_cls.values()), "unit_goals": len(unit_cls),
                   "vocabulary_words": len(voc),
                   "named_type_constants": {t: sorted(named_classes(r)) for t, r in types.items()},
                   "leaked_words": {t: leaked_words(r["text"], voc - named_classes(r)) for t, r in types.items()}},
        "types": types,
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def table(doc: dict) -> str:
    lines = []
    for t, r in doc["types"].items():
        lines.append(f"== {t} ({r['walkthroughs']} walkthroughs; kept {len(r['steps'])} steps)")
        lines += ["   " + x for x in r["text"].split("\n")]
        dropped = [f"{x['step']}#{x['occurrence']} {x['share']:.2f}" for x in r["step_table"] if not x["kept"]]
        lines.append("   dropped (< 0.80): " + (", ".join(dropped) or "-"))
        lines.append("   symbols: " + "; ".join(f"{s} -> {v['class']} {v['walkthroughs']}/{r['walkthroughs']} = "
                                                  f"{v['share']:.2f}{' NAMED' if v['named'] else ''}"
                                                  for s, v in r["names"].items()))
    c = doc["checks"]
    lines.append(f"checks: bank goals classified {c['bank_goals_classified']}/{c['bank_goals']}, unit goals "
                 f"{c['unit_goals_classified']}/{c['unit_goals']}, leaked words "
                 f"{sum(len(v) for v in c['leaked_words'].values())}")
    return "\n".join(lines)


def problems(doc: dict) -> list[str]:
    c, p = doc["checks"], []
    if c["bank_goals_classified"] != c["bank_goals"] or c["unit_goals_classified"] != c["unit_goals"]:
        p.append("a goal is not classified to its own type by the wordings")
    if any(c["leaked_words"].values()):
        p.append(f"object/receptacle words in a rule: {c['leaked_words']}")
    game_places = {t: [s for s, v in r["names"].items() if v["named"] and s in GAME_PLACES] for t, r in doc["types"].items()}
    if any(game_places.values()):
        p.append(f"a game-dependent place passed the naming threshold (coordinator: stays a symbol): {game_places}")
    if any(not r["steps"] for r in doc["types"].values()):
        p.append("a type has no step above the threshold")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="derive / check the frozen type rules")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    doc = build()
    text = dumps(doc)
    print(table(doc))
    probs = problems(doc)
    if probs:
        print(f"PROBLEMS: {probs}")
        return 1
    if a.write:
        if RULES_FILE.is_file() and RULES_FILE.read_text(encoding="utf-8") != text:
            print(f"REFUSED: {RULES_FILE.name} exists and differs (frozen)")
            return 1
        RULES_FILE.parent.mkdir(parents=True, exist_ok=True)
        RULES_FILE.write_text(text, encoding="utf-8", newline="\n")
    if not RULES_FILE.is_file() or RULES_FILE.read_text(encoding="utf-8") != text:
        print(f"{RULES_FILE.name} missing or differs from a fresh derivation")
        return 1
    print(f"{RULES_FILE.relative_to(ROOT).as_posix()} sha256 {sha256(RULES_FILE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
