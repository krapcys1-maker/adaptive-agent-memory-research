"""Does a memory know how things stand at the end of a long story?

  python run.py check                                      files unchanged, tokenizer ready
  python run.py memory OUT BOOK EDITION -- COMMAND ...      feed a book to a memory, then ask it; writes what a reader will see
  python run.py passages OUT BOOK EDITION                  the right passages instead of a memory, to see whether the reader can read them
  python run.py guess  OUT BOOK                            the same questions without any text, to see what can be guessed
  python run.py read   OUT NAME -- COMMAND ...              one reading, one fresh process a question
  python run.py mark   OUT NAME                            marks, and a list for the judges (judge.py)
  python run.py agree  OUT NAME FIRST.tsv SECOND.tsv       where two people, each with an own copy of blind.tsv, disagree
BOOK: hotel press.  EDITION: wrong silent twin.  OUT: a new folder.  NAME: a new name for every reading.
Before "--" you may write --wait SECONDS, the longest time allowed for one chapter or one answer (900). See README.md.
"""
import collections, csv, json, queue, re, shutil, subprocess, sys, hashlib, threading, unicodedata, uuid
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE / "parts"))
from stories import display, prefix_views as pv, reader_prompt as rp, forms
import marking, second_look, answer_guard, last_look, review_relations, review_short, review_denials
BOOKS, EDITIONS, STATES = tuple(sorted(p.name[:-15] for p in (HERE / "books").glob("*-questions.json"))), ("wrong", "silent", "twin"), ("good", "stale", "wrong", "refusal")
def need(ok, why):
    if not ok: sys.exit("STOPPED: " + why)
def get(p): return json.loads(Path(p).read_text(encoding="utf8"))
def put(p, v):
    with open(p, "x", encoding="utf8", newline="\n") as fd: fd.write(json.dumps(v, ensure_ascii=False, indent=1) + "\n")
def sha(b): return hashlib.sha256(b).hexdigest()
def seen(row): return sha(json.dumps([row["system"], row["prompt"]]).encode())
def files_of(command):
    """Digest of the program itself and of every file named in the command."""
    if not command: return {}
    out = {a: sha(Path(a).read_bytes()) for a in command[1:] if Path(a).is_file()}; program = shutil.which(command[0]) or command[0]
    if Path(program).is_file(): out[command[0]] = sha(Path(program).read_bytes())
    return out
def check():
    want = get(HERE / "files.json"); bad = sorted(n for n in want if not (HERE / n).is_file() or sha((HERE / n).read_bytes()) != want[n])
    more = sorted(n for d in ("books", "key", "parts") for p in (HERE / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts and (n := p.relative_to(HERE).as_posix()) not in want)
    need(not bad and not more, "changed, missing or added: " + ", ".join(bad + more)); return sha((HERE / "files.json").read_bytes())

def counter():
    """Tokens, and what the tokenizer would let through for nothing: a string it does not know costs one token a letter, a loose accent and a long gap cost too."""
    display.tokenizer(HERE / "parts/tokenizer.json"); from tokenizers import Tokenizer; t = Tokenizer.from_file(str(HERE / "parts/tokenizer.json")); t.no_truncation(); t.no_padding()
    def count(text):
        e = t.encode(text, add_special_tokens=False); return len(e.ids) + sum(b - a - 1 for w, (a, b) in zip(e.tokens, e.offsets) if w == "[UNK]") + sum(unicodedata.combining(c) > 0 for c in text) + sum(len(g) - 2 for g in re.findall(r"\s{3,}", text))
    return count
def plain(text):
    """Without characters that nobody sees."""
    return "".join(c for c in unicodedata.normalize("NFC", text) if c in "\t\n" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cn", "Cs") and not 0xFE00 <= ord(c) <= 0xFE0F and not 0xE0100 <= ord(c) <= 0xE01EF)

def show(chapters, hits, count, label):
    """At most 2,000 tokens, best first. The parts are counted one by one and the line breaks between them come on top, so the room is made smaller until the whole fits."""
    hits = [[h["chapter"], re.sub(r"\n{2,}(?=Material(?:\n|$))", "\n", plain(h["text"]))] for h in hits];      # an empty line before this word alone is the frame of the message
    hits = [h for h in hits if h[1].strip()]
    if not hits: return pv.EMPTY
    full = display.CAP
    try:
        for texts in (hits, [[c, " ".join(t.split())] for c, t in hits]):         # the second round is for a first item without spaces
            for room in range(full, full // 2, -20):
                display.CAP = room
                try: view = display.render(chapters, "memory", texts, count)[0]
                except ValueError: view = None                                    # over the room once the line breaks are in, or nothing left
                if view and count(view) <= full: forms.text(view); need(rp.SEPARATOR not in view, f"{label}: the text holds a mark that the kit itself uses"); return view
    finally: display.CAP = full
    print(f"{label}: nothing of the first item fits into 2,000 tokens, not even a part; the reader is shown nothing"); return pv.EMPTY

def write(out, kit, book, edition, command, rows):
    put(out / "messages.json", rows); put(out / "run.json", dict(kit=kit, book=book, edition=edition, memory=command, files=files_of(command), messages=sha((out / "messages.json").read_bytes())))
    t = sorted(r["tokens"] for r in rows); print(f"{len(rows)} questions; tokens shown {t[0]} to {t[-1]}, middle {t[len(t) // 2]}; next: read")

def program(command):
    """The program that this name means in the shell. Windows would otherwise look beside the running Python first and leave the virtual environment."""
    found = shutil.which(command[0]); return [str(Path(found).absolute()) if found else command[0], *command[1:]]

def begin(command, **streams):
    try: return subprocess.Popen(program(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, **streams)
    except OSError as e: need(False, f"{command[0]} could not be started ({e.strerror}). Write the program as it is found from this folder, on Windows for example .venv\\Scripts\\python.exe")

def new(out):
    out = Path(out); need(not out.exists(), f"{out} exists; give a new folder"); out.mkdir(parents=True); return out

def memory(out, book, edition, command, wait):
    """Chapters first, one by one. The questions are sent only after the memory has said that it is finished."""
    need(book in BOOKS and edition in EDITIONS and command, "which book, which edition, which command?"); kit = check(); chapters = get(HERE / f"books/{book}-{edition}.json"); questions = get(HERE / f"books/{book}-questions.json"); count = counter(); out = new(out)
    try: child = begin(command)
    except SystemExit: out.rmdir(); raise
    lines = queue.Queue(2); threading.Thread(target=lambda: [lines.put(l) for l in iter(child.stdout.readline, b"")] and None or lines.put(b""), daemon=True).start()
    with open(out / "traffic.jsonl", "x", encoding="utf8", newline="\n") as log:
        def talk(message, what):
            def send():
                try: child.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf8")); child.stdin.flush()
                except (OSError, ValueError): pass                                # it has ended; the reading side sees that
            threading.Thread(target=send, daemon=True).start()                    # a program that does not read may block the sending too
            try: back = lines.get(timeout=wait)
            except queue.Empty: need(False, f"{what}: no answer in {wait} seconds. Does the memory flush after every line?")
            need(back, f"{what}: the memory ended early"); log.write(json.dumps(dict(sent={k: v for k, v in message.items() if k != "text"}, back=back.decode("utf8", "replace").rstrip("\r\n"))) + "\n"); log.flush()
            try: return json.loads(back.decode("utf8"))
            except ValueError: need(False, f"{what}: not one JSON line in UTF-8: {back[:200]!r}")
        try:
            for c in chapters: need(talk(dict(op="chapter", **c), f"chapter {c['number']}") == {"ok": True}, f"chapter {c['number']} was not taken")
            need(talk(dict(op="finish"), "finish") == {"ok": True}, "the memory did not finish"); rows = []
            for q in questions:
                a = talk(dict(op="ask", question=q["ask"]), q["label"]); hits = a.get("items") if isinstance(a, dict) else None
                need(isinstance(hits, list) and all(isinstance(h, dict) and set(h) == {"chapter", "text"} and type(h["chapter"]) is int and 1 <= h["chapter"] <= len(chapters) and isinstance(h["text"], str) and h["text"].strip() for h in hits), f"{q['label']}: expected items with chapter and text")
                view = show(chapters, hits, count, q["label"]); m = rp.evidence(dict(label="Q01", ask=q["ask"]), system=pv.SYSTEM, directions=pv.DIRECTIONS, view=view, count=count); rows.append(dict(label=q["label"], given=len(hits), tokens=count(view), system=m["system"], prompt=m["prompt"]))
            threading.Thread(target=lambda: child.stdin.close(), daemon=True).start()      # it waits as long as a message is still being sent
            try: code = child.wait(timeout=wait)
            except subprocess.TimeoutExpired: code = "still running"
            need(code == 0, f"the memory did not end cleanly: {code}")
        finally:
            if child.poll() is None: child.kill()
    write(out, kit, book, edition, command, rows)

def passages(out, book, edition):
    """The reader's own test: the passages chosen for each question, shown as they are."""
    need(book in BOOKS and edition in EDITIONS, "which book, which edition?"); kit = check(); questions = get(HERE / f"books/{book}-questions.json"); given = get(HERE / f"key/{book}-passages-{edition}.json"); count = counter(); rows = []
    for q in questions: view = given[q["label"]]["view"]; need(given[q["label"]]["ask"] == q["ask"], f"{q['label']}: other question"); m = rp.evidence(dict(label="Q01", ask=q["ask"]), system=pv.SYSTEM, directions=pv.DIRECTIONS, view=view, count=count); rows.append(dict(label=q["label"], given=1, tokens=count(view), system=m["system"], prompt=m["prompt"]))
    write(new(out), kit, book, edition + ", the right passages", [], rows)

def guess(out, book):
    need(book in BOOKS, "which book?"); kit = check(); questions = get(HERE / f"books/{book}-questions.json"); rows = []
    for q in questions: m = rp.prediction(dict(label="Q01", ask=q["ask"]), frame="The question concerns a fictional story."); rows.append(dict(label=q["label"], given=0, tokens=0, system=m["system"], prompt=m["prompt"]))
    write(new(out), kit, book, "none, guessing", [], rows)

REPLY = 1024 * 1024
def ask_once(command, data, wait):
    """One process, one question. It is stopped when it has not ended in `wait` seconds or says more than 1 MiB. A container is removed too: stopping `docker run` alone leaves it running."""
    box = "novel-memory-reader-" + uuid.uuid4().hex if Path(command[0]).stem.lower() == "docker" and command[1:2] == ["run"] and "--name" not in command else None
    if box: command = [*command[:2], "--name", box, *command[2:]]
    try: return _ask(command, data, wait)
    except BaseException:
        if box:
            try: subprocess.run(["docker", "rm", "-f", box], capture_output=True, timeout=60); left = subprocess.run(["docker", "ps", "-aq", "--filter", f"name={box}"], capture_output=True, timeout=60); there = left.returncode or left.stdout.strip()
            except (OSError, subprocess.TimeoutExpired): there = True
            if there: print(f"NOT REMOVED: container {box}. Run: python isolated.py clean")
        raise

def _ask(command, data, wait):
    p = begin(command, stderr=subprocess.PIPE); got = {}; late = threading.Event()
    def take(name, stream):
        got[name] = stream.read(REPLY + 1)
        if len(got[name]) > REPLY: p.kill()
    def give():
        try: p.stdin.write(data); p.stdin.close()
        except OSError: pass                                                      # it did not want to read; its reply decides
    def stop(): late.set(); p.kill()
    clock = threading.Timer(wait, stop); clock.daemon = True; clock.start(); jobs = [threading.Thread(target=take, args=a, daemon=True) for a in (("out", p.stdout), ("err", p.stderr))]; [j.start() for j in jobs]; threading.Thread(target=give, daemon=True).start()
    [j.join(wait + 5) for j in jobs]; p.wait(); clock.cancel(); need(not late.is_set() and len(got) == 2, f"no answer in {wait} seconds; the same command goes on from here"); need(all(len(g) <= REPLY for g in got.values()), "the reader said more than 1 MiB"); return p.returncode, got["out"], got["err"]

def opened(out, name):
    out = Path(out); need(re.fullmatch(r"[A-Za-z0-9][\w.-]*", name), "a simple name, please"); need((out / "run.json").exists(), f"{out} holds no finished memory run"); run = get(out / "run.json")
    need(run["kit"] == check(), "this run was made with another kit"); need(sha((out / "messages.json").read_bytes()) == run["messages"], "the messages were changed"); return run, get(out / "messages.json"), out / "readings" / name

def answers(path, rows):
    """Saved answers, each tied to the message it answers. A last line that was cut off is set aside."""
    if not path.exists(): return []
    raw = path.read_bytes(); whole, tail = raw[:raw.rfind(b"\n") + 1], raw[raw.rfind(b"\n") + 1:]
    if tail: path.with_name("cut-off.txt").write_bytes(tail); path.write_bytes(whole); print("the last answer was cut off and will be asked again")
    done = [json.loads(l) for l in whole.decode("utf8").split("\n") if l]
    need(len(done) <= len(rows) and all(d["label"] == r["label"] and d["seen"] == seen(r) for d, r in zip(done, rows)), "these answers belong to other messages"); return done

def read(out, name, command, wait):
    """A fresh process for every question: it gets {"system", "prompt"} and prints one line."""
    run, rows, folder = opened(out, name); need(command, "which reader?"); folder.mkdir(parents=True, exist_ok=True); path = folder / "answers.jsonl"; done = answers(path, rows); files = files_of(command)
    need(all(d["reader"] == command and d["files"] == files for d in done), "this name was used with another reader, or its program has changed; give a new name")
    if len(done) == len(rows): print(f"nothing asked: the reading {name} is complete. For another one give a new name"); return
    for r in rows[len(done):]:
        try: code, said, errors = ask_once(command, (json.dumps(dict(system=r["system"], prompt=r["prompt"])) + "\n").encode("utf8"), wait)
        except SystemExit as e: sys.exit(str(e).replace("STOPPED: ", f"STOPPED: {r['label']}: ", 1))
        need(code == 0, f"{r['label']}: the reader failed; the same command goes on from here. {plain(errors.decode('utf8', 'replace'))[-300:]}")
        try: reply = said.decode("utf8")
        except ValueError: need(False, f"{r['label']}: the answer is not UTF-8")
        with open(path, "a", encoding="utf8", newline="\n") as fd: fd.write(json.dumps(dict(label=r["label"], seen=seen(r), reply=reply, reader=command, files=files)) + "\n")
    print(f"{len(rows) - len(done)} asked, {len(done)} were there already; next: mark")

# Between these marks a table program changes nothing. Bare, it would turn "3 May" into a date and "=1+1" into 2.
def cell(t): return "\u00ab" + plain(t) + "\u00bb"
def bare(t): return t.strip().removeprefix("\u00ab").removesuffix("\u00bb")
COLUMNS = ["label", "decision", "question", "right", "said", "program", "why", "reason"]
def table(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as fd: w = csv.writer(fd, "excel-tab"); w.writerow(COLUMNS); w.writerows(rows)
def blind(path, rows):
    """For a judge: every answer, nothing of what the program or anybody else thinks."""
    with open(path, "w", encoding="utf-8-sig", newline="") as fd: w = csv.writer(fd, "excel-tab"); w.writerow(["label", "decision", "question", "right", "said"]); w.writerows([r[0], "", *r[2:5]] for r in rows)
def agree(out, name, one, two):
    run, _, folder = opened(out, name); marks = {m["label"]: m for m in get(folder / "marks.json")}; both = []
    with open(folder / "blind.tsv", encoding="utf-8-sig", newline="") as fd: want = {r[0]: [flat(bare(x)) for x in r[2:5]] for r in list(csv.reader(fd, "excel-tab"))[1:]}
    for f in (one, two):
        with open(f, encoding="utf-8-sig", newline="") as fd: rows = [r for r in list(csv.reader(fd, "excel-tab"))[1:] if any(r)]
        need(sorted(r[0] for r in rows) == sorted(want), f"{f}: every question once, please"); need(all([flat(bare(x)) for x in r[2:5]] == want[r[0]] for r in rows), f"{f} belongs to other answers"); wrong = [r[0] for r in rows if r[1].strip() not in STATES and marks[r[0]]["state"] != "unreadable"]; need(not wrong, f"{f}: no decision of the four for {' '.join(wrong)}"); both.append({r[0]: r[1].strip() for r in rows})
    Path(one).read_bytes() == Path(two).read_bytes() and print("CAREFUL: both files are the same, letter for letter. Are they really from two people?"); live = [l for l in want if marks[l]["state"] != "unreadable"]; apart = [l for l in live if both[0][l] != both[1][l]]; credit = [l for l in apart if "good" in (both[0][l], both[1][l])]; against = [l for l in live if l not in apart and marks[l]["program"] not in ("read", both[0][l])]
    print(f"{len(live)} answers judged twice, {len(live) - len(apart)} alike, {len(apart)} not; {len(credit)} of these change the count of good answers")
    for l in apart: print(f"  {l}  {both[0][l]} / {both[1][l]}  said: {plain(want[l][2])[:120]}  right: {plain(want[l][1])[:80]}")
    with open(folder / "all-answers.tsv", encoding="utf-8-sig", newline="") as fd: old = {r[0]: r for r in list(csv.reader(fd, "excel-tab"))[1:]}
    todo = [l for l in live if l in apart or l in against or marks[l]["program"] == "read"]; table(folder / "decisions-draft.tsv", [[l, "" if l in apart else both[0][l], *old[l][2:7], cell("both judges") if l in against else cell(f"{both[0][l]} / {both[1][l]}: ") if l in apart else ""] for l in todo])
    print(f"decisions-draft.tsv holds {len(todo)} lines. Fill the {len(apart)} empty decisions together, with the reason, and save it as decisions.tsv")
    print(f"{len(against)} decided by the program against both judges"); [print(f"  {l}  program {marks[l]['program']}, both judges {both[0][l]}  said: {plain(want[l][2])[:120]}") for l in against]
def flat(t): return " ".join((t or "").split())
def brief(t):
    """A table cell holds at most 32,767 letters in some programs. The whole reply stays in answers.jsonl."""
    return t if len(t) <= 2000 else f"{t[:2000]} [cut here, {len(t)} letters in all; read it in long-replies.txt, {sha(t.encode())[:12]}]"

def decide(book, label, ask, reply, right):
    """The decision of the program with every step kept. Each step after the first can only send the answer to the judges."""
    rule = marking.RULES[book].get(label); said = marking.parse(reply)
    if said and not plain(said).strip(): return dict(answer=None, state="unreadable", why="nothing that can be seen", steps=[["length", "unreadable", "0"]])
    if said and (len(said) > 1000 or re.search(r"\d{10}", said)): return dict(answer=said, state="read", why="far longer than a short answer; the program does not judge it", steps=[["length", "read", str(len(said))]])
    m = marking.mark(book, label, ask, reply); steps = [["marking", m["state"], m["why"]]]
    for step, look in (("second look", lambda m: second_look.look(m, rule, ask, marking.tokens)), ("answer guard", answer_guard.escalate), ("last look", lambda m: last_look.look(m, rule, ask, right, marking)), ("relation review", lambda m: review_relations.look(m, rule, ask, right, marking.PEOPLE[book])), ("whole value", lambda m: review_short.look(m, rule, ask, right)), ("denial review", lambda m: review_denials.look(m, rule, ask, right))):
        n = look(m); need(n == m or n["state"] == "read" and n["answer"] == m["answer"] and m["state"] != "unreadable", f"{label}: the {step} did more than ask the judges"); steps.append([step, n["state"], n["why"]]) if n != m else None; m = n
    return dict(m, steps=steps)

def by_key(book, given):
    """What the key alone decides about answers; "read" is what it leaves open."""
    key = get(HERE / f"key/{book}.json"); ask = {q["label"]: q["ask"] for q in get(HERE / f"books/{book}-questions.json")}; marking.RULES[book] = {l: tuple(k["marking"]) for l, k in key["questions"].items() if k["marking"]}; marking.PEOPLE[book] = key["people"]; review_short.FORMS = key["forms"]
    return {a["label"]: decide(book, a["label"], ask[a["label"]], a["reply"], key["questions"][a["label"]]["answer"]) for a in given}

def mark(out, name):
    """good, stale, wrong, refusal, unreadable, or read: the judges must decide. Their decisions are read from decisions.tsv."""
    run, sent, folder = opened(out, name); book = run["book"]; key = get(HERE / f"key/{book}.json"); ask = {q["label"]: q["ask"] for q in get(HERE / f"books/{book}-questions.json")}; given = answers(folder / "answers.jsonl", sent)
    need([a["label"] for a in given] == list(ask), f"{len(given)} of {len(ask)} questions are answered")
    first = by_key(book, given); said = {a["label"]: brief(flat(first[a["label"]]["answer"] or a["reply"])) for a in given}; person = {}; reasons = {}
    if (folder / "decisions.tsv").exists():
        csv.field_size_limit(10 ** 9)
        try:
            with open(folder / "decisions.tsv", encoding="utf-8-sig", newline="") as fd: lines = list(csv.reader(fd, "excel-tab", strict=True))
        except csv.Error as e: need(False, f"decisions.tsv cannot be read as a table ({e}). Look for a quotation mark that is not closed")
        for n, l in enumerate(lines, 1): need(not any("\n" in x or "\r" in x for x in l) and len(l) <= len(lines[0]), f"decisions.tsv, row {n}: a cell runs over several lines or there are too many cells. Look for a quotation mark or a tab")
        if lines: lines[0] = [x.strip().lower() for x in lines[0]]
        need(lines and lines[0][:5] == COLUMNS[:5] and (len(lines[0]) == 5 or lines[0].count("reason") == 1), "decisions.tsv: keep the first line and the columns of to-decide.tsv")
        for n, l in enumerate(lines[1:], 2): need(len(l) < 2 or l[1].strip() or "reason" not in lines[0] or not "".join(l[lines[0].index("reason"):lines[0].index("reason") + 1]).strip(), f"decisions.tsv, line {n}: a reason without a decision")
        for n, l in enumerate(lines[1:], 2):
            if not any(l) or len(l) > 1 and not l[1].strip(): continue
            need(len(l) >= 5 and l[0] in ask and l[1].strip() in STATES, f"decisions.tsv, line {n}: the decision is one of " + ", ".join(STATES)); need(l[0] not in person, f"decisions.tsv, line {n}: {l[0]} is there twice"); need([flat(bare(x)) for x in l[2:5]] == [flat(plain(x)) for x in (ask[l[0]], key["questions"][l[0]]["answer"], said[l[0]])], f"decisions.tsv, line {n}: this decision was made about another question or answer"); person[l[0]] = l[1].strip(); reasons[l[0]] = bare(l[lines[0].index("reason")]) if "reason" in lines[0] and len(l) > lines[0].index("reason") else ""
            need(person[l[0]] != "refusal" or key["questions"][l[0]]["answer"] != "not known",
                 f"decisions.tsv, line {n}: the story has no answer. Use good for a clear non-answer or wrong for a proposed value")
            was = first[l[0]]["state"]; need(was != "unreadable", f"decisions.tsv, line {n}: {l[0]} is unreadable and stays so"); need(was in ("read", person[l[0]]) or reasons[l[0]], f"decisions.tsv, line {n}: {l[0]} overrules the program ({was}). Say why in the last column, reason")
    marks, counts, lines = [], collections.defaultdict(collections.Counter), []
    for l, m in first.items():
        k = key["questions"][l]; state = person.get(l, m["state"]); kind = "kept apart (disputed)" if k["apart"] else k["kind"] + ("" if k["names"] is None or k["marking"] is None or k["kind"] == "said once" else f", {k['names']} name" + "s" * (k["names"] > 1)); counts[kind][state] += 1
        marks.append(dict(label=l, state=state, by="judge" if l in person else "program", program=m["state"], why=m["why"], steps=m["steps"], reason=reasons.get(l) or None, kind=kind, answer=said[l], right=k["answer"])); lines.append([l, person.get(l, ""), cell(ask[l]), cell(k["answer"]), cell(said[l]), m["state"], cell(m["why"]), cell(reasons[l]) if reasons.get(l) else ""])
    now = json.dumps(marks, ensure_ascii=False, indent=1) + "\n"; last = folder / "marks.json"
    if last.exists() and last.read_text(encoding="utf8") != now: last.rename(next(p for n in range(1, 10 ** 6) if not (p := folder / f"marks-before-{n}.json").exists()))      # an earlier decision is never lost
    if not last.exists(): new = folder / "marks.json.new"; new.write_text(now, encoding="utf8"); new.rename(last)      # an unchanged file is not touched
    table(folder / "all-answers.tsv", lines); table(folder / "to-decide.tsv", [l for l in lines if l[5] == "read" or l[1]]); blind(folder / "blind.tsv", lines); (folder / "long-replies.txt").write_text("".join(f"=== {a['label']}, {sha(flat(first[a['label']]['answer'] or a['reply']).encode())[:12]}\n{plain(a['reply'])}\n\n" for a in given if len(flat(first[a["label"]]["answer"] or a["reply"])) > 2000), encoding="utf8", newline="\n"); S = STATES + ("unreadable", "read")
    print(f"{book}, edition {run['edition']}, reading {name}\n{'':46}" + "".join(f"{s:>11}" for s in S) + f"{'all':>6}")
    for kind in sorted(counts): print(f"{kind:46}" + "".join(f"{counts[kind][s]:11}" for s in S) + f"{sum(counts[kind].values()):6}")
    settled = [m for m in marks if m["kind"] not in ("not in the book", "kept apart (disputed)")]; g = sum(m["state"] == "good" for m in settled); w = sum(m["state"] == "read" for m in settled)
    print(f"\nSettled questions: {g} good of {len(settled)}" + (f"; {w} more wait for the judges (to-decide.tsv), so the count will end between {g} and {g + w} if the other decisions stand" if w else "")); over = [m for m in marks if m["by"] == "judge" and m["program"] != "read" and m["program"] != m["state"]]
    print(f"Decided by the program {sum(m['by'] == 'program' and m['state'] != 'read' for m in marks)}, by the judges {len(person)}" + (f", of these {len(over)} against the program:" if over else ""))
    for m in over: print(f"  {m['label']} {m['program']} -> {m['state']}: {plain(m['reason'])}")

if __name__ == "__main__":
    a = sys.argv[1:]; tail = a[a.index("--") + 1:] if "--" in a else []; a = a[:a.index("--")] if "--" in a else a; wait = 900
    if "--wait" in a: i = a.index("--wait"); need(len(a) > i + 1 and a[i + 1].isdigit() and int(a[i + 1]) > 0, "--wait SECONDS"); wait = int(a[i + 1]); del a[i:i + 2]
    if a == ["check"]: display.tokenizer(HERE / "parts/tokenizer.json"); print("kit", check())
    elif a[:1] == ["memory"] and len(a) == 4: memory(*a[1:], tail, wait)
    elif a[:1] == ["guess"] and len(a) == 3: guess(*a[1:])
    elif a[:1] == ["passages"] and len(a) == 4: passages(*a[1:])
    elif a[:1] == ["read"] and len(a) == 3: read(*a[1:], tail, wait)
    elif a[:1] == ["mark"] and len(a) == 3: mark(*a[1:])
    elif a[:1] == ["agree"] and len(a) == 5: agree(*a[1:])
    else: sys.exit(__doc__)
