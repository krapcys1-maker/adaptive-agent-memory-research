"""Pelne badanie "kiedy": 2700 rozegran, 300 gier z zadania.jsonl. Program malej proby (kiedy-lekcja/gry_proba.py) bez zmian w grze, poleceniu i czytaniu odpowiedzi. WSL, model na 127.0.0.1:8001.
uzycie: gry.py    kody: 0 komplet, 4 STOP, NIE albo przed godzina START, 5 bledy, 8 inny bieg, 9 brak zgody albo badanie juz zrobione
Suchy przebieg bez modelu robi na_sucho.py: ta sama funkcja gra(), udawany serwer, inny port i folder."""
import glob, importlib.util, json, multiprocessing as mp, os, sys, time
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import zestaw as Z
RUCHOW, NARAZ = 20, 16
D = os.path.expanduser("~/test-a-feasibility/alfworld_data/json_2.1.1")
USTAWIENIA = {"model": "Qwen/Qwen3-4B-Instruct-2507-FP8", "temperature": .7, "max_tokens": 2048, "min_tokens": 8, "format_reminder": True}
WSTEP = ("\nHere are your notes from earlier days. Things in this room are moved from time to time, so a note about where a thing was can be out of date. "
         "Today is day 30.\n\nNotes:\n{notatki}\n")
def silnik():
    s = importlib.util.spec_from_file_location("v6", Z.sciezka(Z.AGENT)); A = importlib.util.module_from_spec(s); s.loader.exec_module(A)
    if {k: A.CFG[k] for k in USTAWIENIA} != USTAWIENIA: raise RuntimeError("inne ustawienia modelu")
    return A
def ziarno(A, task, wersja, powt, krok): return A._h("kiedy-pelne", task, wersja, powt, krok) % 2**31
def pytanie(A, hist, cur, info, goal, notatki):          # cale pytanie do modelu, jak w "warunku"
    adm = "\n ".join(f"'{x}'" for x in info["admissible_commands"] if x != "help")
    if not hist: p = A.TEMPLATE_NO_HIS.format(current_observation=cur, admissible_actions=adm)
    else:
        ah = "\n".join(f"[Observation {i + 1}: '{o}', Action {i + 1}: '{a}']" for i, (o, a) in enumerate(hist))
        p = A.TEMPLATE.format(task_description=goal, step_count=len(hist), history_length=len(hist), action_history=ah, current_step=len(hist) + 1, current_observation=cur, admissible_actions=adm)
    return p + WSTEP.format(notatki="\n".join(notatki)) + A.ACTION_INSTR + A.FORMAT_REMINDER
def otworz(A, zad):                                      # -> gra, pierwszy widok z poleceniem w jednym brzmieniu, info, polecenie z gry
    import textworld, textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    env = textworld.gym.make(textworld.gym.register_game(os.path.join(D, *zad["task"].split("/"), "game.tw-pddl"), textworld.EnvInfos(won=True, admissible_commands=True), max_episode_steps=RUCHOW, wrappers=[AlfredDemangler(), AlfredInfos]))
    obs, info = env.reset(); stary = A.goal_of(obs)
    if not stary or stary.rstrip(".") != zad["cel_gry"].rstrip(".") or obs.count(stary) != 1: raise RuntimeError(f"inne polecenie w grze: {stary!r}")
    obs = obs.replace(stary, zad["cel"]); r = obs.split("\n\n", 1)[-1]; return env, (r if "Your task is to" in r else obs), info, stary
def gra(j):
    zad, wersja, powt, bieg, adres, pierwsze, starty = j; t0 = time.time(); env = None; kto = {"task": zad["task"], "rodzaj": zad["rodzaj"], "wersja": wersja, "powt": powt, "bieg": bieg}; suchy = bieg == "SUCHY"
    try:
        if not suchy:
            if Z.stoi(): return {"stop": 1}
            if Z.bieg_id() != bieg: raise RuntimeError("pliki zmienione w trakcie")
        with open(starty, "a", encoding="utf8", newline="\n") as s: s.write(json.dumps({**kto, "kiedy": time.strftime("%d.%m %H:%M:%S")}) + "\n")      # start bez zapisanej gry = gra przerwana
        A = silnik(); A.CFG["base_url"] = adres; notatki = zad["notatki"][wersja]; env, cur, info, stary = otworz(A, zad); goal = A.goal_of(cur); hist, kroki, widok, odp, won = [], [], [], [], False
        for krok in range(RUCHOW):
            if not suchy and Z.stoi(): return {"stop": 1}
            p = pytanie(A, hist, cur, info, goal, notatki)
            if krok == 0:
                if pierwsze is not None and Z.suma(p) != pierwsze: raise RuntimeError("pierwsze polecenie inne niz w sprawdzonym suchym przebiegu")
                wyslane = p.split("\n\nNotes:\n")[1].split("\n" + A.ACTION_INSTR)[0].split("\n")                                                   # wyjete z tego, co naprawde idzie do modelu
            zi = ziarno(A, zad["task"], wersja, powt, krok); t, tok, pusta, koniec = A.chat(p, zi)
            if koniec not in ("stop", "length") and not (not t.strip() and pusta >= 4): raise A.ServerError(f"brak odpowiedzi serwera: {pusta} {koniec}")
            a, ok = A.parse_action(t, info["admissible_commands"]); hist.append((cur, a)); cur, _, done, info = env.step(a); won = won or bool(info["won"]); odp.append(t); widok.append(cur)
            kroki.append({"ruch": a, "dozwolony": ok, "koniec": koniec, "zetony": tok, "puste": pusta, "ziarno": zi, "pytanie_sha": Z.suma(p)})
            if done or won: break
        return {**kto, "brzmienie": zad["brzmienie"], "ustawienia": USTAWIENIA, "cel": goal, "cel_gry": stary, "notatki_wyslane": wyslane, "wygrana": won, "ruchow": len(kroki), "zle": sum(not k["dozwolony"] for k in kroki), "uciete": sum(k["koniec"] == "length" for k in kroki),
                "puste": sum(k["puste"] for k in kroki), "zetony": sum(k["zetony"] for k in kroki), "sekund": round(time.time() - t0, 1), "ruchy": [k["ruch"] for k in kroki], "widok": widok, "odpowiedzi": odp, "kroki": kroki}
    except Exception as e: return {**kto, "blad": repr(e)[:300], "kiedy": time.strftime("%d.%m %H:%M:%S")}
    finally:
        try: env is not None and env.close()
        except Exception: pass
def graj(out, bieg, adres, pierwsze, naraz, koniec_nocy, tylko=None):
    L = {z["task"]: z for z in Z.lista()}; K = [k for k in Z.klucze(list(L.values())) if tylko is None or k in tylko]; raw = open(out, "rb").read() if os.path.exists(out) else b""; i = raw.rfind(b"\n") + 1
    if raw[i:]: open(out + ".urwane", "ab").write(raw[i:] + b"\n"); open(out, "r+b").truncate(i)                                              # urwana ostatnia linia idzie obok
    R = [json.loads(l) for l in raw[:i].decode("utf8").splitlines()]; ma = {(r["task"], r["wersja"], r["powt"]) for r in R}
    if any(r["bieg"] != bieg for r in R): print("ten plik ma gry z innego biegu"); return 8
    if len(ma) != len(R) or not ma <= set(K): print("w pliku sa gry powtorzone albo spoza listy"); return 8
    J = sorted((k for k in K if k not in ma), key=lambda k: (Z.suma("kolejnosc|" + k[0]), Z.suma("kolejnosc|" + "|".join(map(str, k))))); print("bieg", bieg, "zrobione", len(ma), "zostalo", len(J), flush=True); bledy = 0      # gry w losowej kolejnosci, mycie wymieszane z podgrzewaniem; wszystkie wersje jednej gry obok siebie, w srodku pomieszane
    if not J: return 0
    J = [(L[t], w, p, bieg, adres, pierwsze and pierwsze[t, w, p], out + ".starty") for t, w, p in J]
    with open(out, "a", encoding="utf8", newline="\n") as f, open(out + ".bledy", "a", encoding="utf8", newline="\n") as fb, mp.get_context("spawn").Pool(naraz, maxtasksperchild=20) as P:
        it = P.imap_unordered(gra, J)
        for _ in J:
            r = None; t0 = time.time()
            while r is None:
                if koniec_nocy(): P.terminate(); print("STOP"); return 4
                if time.time() - t0 > 1500: P.terminate(); print("25 minut bez zadnej skonczonej gry"); return 5
                try: r = it.next(timeout=15)
                except mp.TimeoutError: pass
            if "stop" in r: P.terminate(); print("STOP"); return 4
            g = fb if "blad" in r else f; g.write(json.dumps(r, ensure_ascii=False) + "\n"); g.flush(); os.fsync(g.fileno()); bledy += "blad" in r
            if bledy >= 10: P.terminate(); print("za duzo bledow"); return 5
    print("koniec, bledow", bledy, flush=True); return 5 if bledy else 0
def main():
    if sys.argv[1:]: print("bez argumentow: zakres jest staly, 2700 rozegran"); return 9
    if glob.glob(os.path.join(H, "WYNIK-*.txt")): print("badanie juz zrobione, zgoda nie obejmuje powtorki"); return 9
    try: b = Z.bieg_id()
    except Exception as e: print("brak zgody:", repr(e)); return 9
    if (x := Z.stoi()): print("STOP:", x); return 4
    S = {(r["task"], r["wersja"], r["powt"]): r["sha"] for r in map(json.loads, open(os.path.join(H, Z.SUCHE), encoding="utf8"))}
    if set(S) != set(Z.klucze()): print("suchy przebieg nie ma wszystkich 2700 polecen"); return 9
    return graj(os.path.join(H, Z.WYJSCIE), b, "http://127.0.0.1:8001", S, NARAZ, Z.stoi)
if __name__ == "__main__": sys.exit(main())
