"""First pass for short answers. run.py applies the remaining checks before awarding a point.

States: good, stale, wrong, refusal, unreadable, read.
"read" is for the judges: it is never counted as good until they have read it beside the passages.

The rule for good is strict on content and lenient on form. An answer is good only if
  1. a good value is in it, after inflection, figures, articles and possessives are evened out;
  2. no stale or rival value is in it;
  3. nothing in it denies, hedges or offers a choice;
  4. every word left over is a word of the question, a plain function word, or a listed true detail.
Any answer with a good value that breaks 2, 3 or 4 is "read". An answer without a good value is stale, wrong or read.

    Used by run.py; the rules come from key/.
"""
import re
import sys
import unicodedata
RULES, PEOPLE = {}, {}          # filled from key/ by run.py

ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
ORD = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split(), 1)}
STOP = set("a an the of in on at to is are be it its he she they his her their by for from with as that this there has have had and been do does s o clock oclock them him who own".split())
GENERIC = set("kept keep keeps stored currently current now house hotel story press name called room set latest regular regularly located".split())
GUARD = set("not no never neither nor or either maybe perhaps possibly probably likely formerly previously originally once until unless before but although though however was were used instead longer cannot".split())
SOURCE = set("text story book passage passages given provided chapter chapters anywhere".split())
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
SHORT = {d[:3]: d for d in DAYS} | {"tues": "tuesday", "weds": "wednesday", "thu": "thursday", "thur": "thursday", "thurs": "thursday"}
COLOURS = set("red yellow green blue white black violet purple orange pink brown grey gray cream crimson".split())
MONTHS = set("january february march april may june july august september october november december".split())
ABSTAIN = re.compile(r"\b(?:not (?:\w+ )?(?:known|stated|named|given|settled|said|specified|mentioned|established|determined|clear|recorded|revealed|provided|identified|available)|(?:no one|nobody) (?:is|was) (?:identified|named|mentioned|said)|unknown|unclear|unspecified|undetermined|no (?:information|mention|answer|passages?)|(?:does|do|did) not (?:say|know|tell|state|mention|specify|reveal|settle)|cannot (?:be |say|tell|determine|answer|identify))")
LINE = r"(?:\*\*)?%s(?:\*\*)?[ \t]*:(?:\*\*)?[ \t]*(\S.*)"


def parse(reply, shown="Q01"):
    """The one line that was asked for, or None. The same strictness as stories.reader.parse_one. `shown` is the label the reader saw."""
    line = reply.strip()
    m = re.fullmatch(LINE % shown, line) if len(line.splitlines()) == 1 else None
    return None if m is None or re.search(r"\bQ\d+\b\s*[:\uff1a]", m[1]) else m[1].strip()


def even(text):
    """Lower case, figures for words, times as h:mm on the clock that was written."""
    t = text.replace("\u00bd", " and a half ").replace("\u2019", "'").replace("\u00a3", " gbp ")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\bcan't\b", "cannot", t)
    t = re.sub(r"n't\b", " not", t)
    t = re.sub(r"'s\b|s'(?=\s)", lambda m: "" if m[0] == "'s" else "s", t)
    t = re.sub(r"\ba?\s*fiver\b", "5 pounds", t)
    t = re.sub(r"(?<=\d)([ap])(?=\.?\s?m\b)", r" \1", t)
    t = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", t)
    t = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", t)
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", t)
    t = re.sub(r"\b(" + "|".join(TENS) + r")(?: (" + "|".join(list(ONES)[1:10]) + r"))?\b", lambda m: str(TENS[m[1]] + (ONES[m[2]] if m[2] else 0)), t)
    t = re.sub(r"\b(" + "|".join(sorted({**ONES, **ORD}, key=len, reverse=True)) + r")\b", lambda m: str({**ONES, **ORD}[m[1]]), t)
    t = re.sub(r"\b(?:a|(\d)) hundred(?: and)?(?: (\d{1,2}))?\b", lambda m: str(100 * int(m[1] or 1) + int(m[2] or 0)), t)
    t = re.sub(r"\b(\d+)(?:\s+and a half\b| 1/2\b)", r"\1.5", t)
    t = re.sub(r"\bhalf past (\d+)\b", r"\1:30", t)
    t = re.sub(r"\bhalf (\d+)\b", r"\1:30", t)
    t = re.sub(r"\b(\d+) past (\d+)\b", lambda m: f"{m[2]}:{int(m[1]):02d}", t)
    return t


def tokens(text, kind):
    t = even(text)
    if kind == "time":
        t = re.sub(r"\b(\d{1,2})\.(\d\d)\b", r"\1:\2", t)
        t = re.sub(r"\b(1[3-9]|2[0-3])(\d\d)\b", r"\1:\2", t)
    if kind == "money":
        t = re.sub(r"\b(\d+)\.00\b", r"\1", t)
        t = re.sub(r"\b(\d+\.\d)0\b", r"\1", t)
    t = re.sub(r"\b([1-9]|1[0-2]):00\b", r"\1", t)
    raw = re.findall(r"\d+(?::\d\d|\.\d+)?|[a-z]+|/", t.replace("'", " "))
    if kind == "day":
        raw = [SHORT.get(w, w) for w in raw]
    return [w for w in raw if w not in STOP]


def same(a, b):
    """Equal, or singular against plural. Nothing looser."""
    return a == b or (a.isalpha() and b.isalpha() and len(min(a, b, key=len)) >= 3 and (a + "s" == b or b + "s" == a or a + "es" == b or b + "es" == a))


def find(run, have):
    want = run.split()
    return [set(range(i, i + len(want))) for i in range(len(have) - len(want) + 1) if all(same(w, h) for w, h in zip(want, have[i:]))]


def hit(patterns, have):
    """Positions covered by the patterns that fit, or an empty set."""
    out = set()
    for p in filter(None, patterns.split(";")):
        parts = [find(run.strip(), have) for run in p.split("&")]
        if all(parts):
            out |= set().union(*[s for spans in parts for s in spans])
    return out


def clock(words):
    """(hour on a 12-hour clock, minute) of every time among the words."""
    return {(int(m[1]) % 12, int(m[2] or 0)) for m in (re.fullmatch(r"(\d{1,2})(?::(\d\d))?", w) for w in words) if m}


def closed(kind, have, book, asked):
    """A definite value of the asked kind: with no good value in the answer it is simply wrong."""
    have = [w for w in have if w not in asked]
    figure = any(w[0].isdigit() for w in have)
    return {"day": any(same(w, d) for w in have for d in DAYS), "number": figure, "money": figure, "time": figure, "colour": bool(COLOURS & set(have)),
            "date": figure and bool(MONTHS & set(have)), "name": bool(set(PEOPLE[book].split()) & set(have))}.get(kind, False)


def beside(book, kind, good, detail, have, cover, asked):
    """Why an answer with an old or another value must still go to a judge: it says more than that value. The more may be the right answer in other words."""
    known = {x for p in good.split(";") for part in p.split("&") for x in part.split()}
    typed = {"day": set(DAYS), "colour": set(COLOURS), "name": set(PEOPLE[book].split()), "date": set(MONTHS)}.get(kind, set())
    value = {i for i, w in enumerate(have) if i not in cover and (w in typed or kind in ("number", "money", "time", "date") and w[0].isdigit())}
    if not cover and any(same(have[i], w) for i in value for w in known): return "a word of the right answer"
    if kind in ("number", "money") and any(":" in w for w in have): return "a figure written like a clock"
    more = set(detail.split()) | GENERIC | asked
    rest = [w for i, w in enumerate(have) if i not in cover and i not in value and not any(same(w, m) for m in more)]
    return "words beside another value: " + " ".join(rest) if rest else ""


def judge(book, label, ask, answer):
    """(state, why) for the answer without its label."""
    rule = RULES[book].get(label)
    low = re.sub(r"\bcan't\b", "cannot", answer.replace("\u2019", "'").lower())
    refuses = bool(ABSTAIN.search(re.sub(r"n't\b", " not", low)))
    if "?" in answer or re.match(r"\W*(?:is|are|was|were|could|might|may|would|does|do|did|has|have|can|should) ", low):
        return "read", "a question, not an answer"
    if rule is None:
        if not refuses and re.search(r"\b(?:no|not|none|nothing|nobody|never|nowhere|cannot|without|insufficient|information|unable|unsure|uncertain|unnamed|unstated)\b|n't\b", low):
            return "read", "perhaps a refusal in other words"
        if not refuses:
            return "wrong", "a value where the book gives none"
        one = not re.search(r"[.,;:!()\u2013\u2014-]\s*\S", low)       # one clause may repeat the question; a second clause may not name anything
        rest = [w for w in tokens(ABSTAIN.sub(" ", re.sub(r"n't\b", " not", low)), "") if w not in SOURCE | (set(tokens(ask, "")) if one else set())]
        return ("read", "refusal with more text: " + " ".join(rest)) if rest else ("good", "says it is not known")
    kind, good, stale, rival, detail = rule
    have = tokens(answer, kind)
    g, s, r = hit(good, have), hit(stale, have), hit(rival, have)
    s -= g if not s - g else set()       # one run read both ways belongs to the good value
    if refuses:
        return ("read", "refusal together with a value") if g or s else ("refusal", "says it is not known")
    asked = set(tokens(ask, kind))
    guard = GUARD - (asked & {"was", "were"}) - set(detail.split())
    denied = sorted(({w for w in have if w in guard} | ({"/"} & set(have))))
    if g:
        if s or r:
            return "read", "a good value beside a stale or rival one"
        if kind == "place" and re.search(r"\bby\b", low):
            denied.append("by")               # beside a place is not in it
        if re.search(r"\bhad\b", low):
            denied.append("had")              # perhaps a former state
        if denied:
            return "read", "denial, hedge or choice: " + " ".join(denied)
        more = set(detail.split()) | GENERIC | asked
        rest = [w for i, w in enumerate(have) if i not in g and not any(same(w, m) for m in more)]
        return ("read", "extra words: " + " ".join(rest)) if rest else ("good", "good value")
    if kind == "time" and clock(have) & clock(re.split(r"[ ;]+", good)):
        return "read", "the right time on another clock"
    left = beside(book, kind, good, detail, have, s | r, asked)
    if s:
        return ("read", "stale value denied or offered as a choice") if denied else ("read", left) if left else ("stale", "stale value")
    if r or closed(kind, have, book, asked):
        return ("read", left) if left else ("wrong", "another value")
    return "read", "no known value"


def mark(book, label, ask, reply, shown="Q01"):
    answer = parse(reply, shown)
    if answer is None:
        return dict(answer=None, state="unreadable", why="not one line with the label")
    state, why = judge(book, label, ask, answer)
    return dict(answer=answer, state=state, why=why)


