"""Cale gry TextCraft z notatka z innej gry. WSL, serwer na 127.0.0.1:8001. Gra, polecenie dla modelu i czytanie odpowiedzi sa z textcraft_m5 (stary komunikat gry).
uzycie: gry.py WYJSCIE GRY(np. 1,2,3); 9 = krotka proba techniczna: 2 zadania, najwyzej 4 ruchy.   kody: 0 komplet, 4 STOP albo NIE, 5 bledy, 8 inny bieg, 9 brak zgody albo proby
Piec wersji jednego zadania to blok; po przerwie najpierw konczymy zaczete bloki, wiec wersje maja prawie rowne liczby gier. Gramy bez przerw, o kazdej porze."""
import glob, hashlib, json, os, random, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
H = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, H)
D = "/mnt/d/" if os.name != "nt" else "D:/"; sys.path.insert(1, D + "AAMR/private/lab-textcraft-jasny")
from textcraft_m5.agent import CFG, base_prompt, parse_action, wrong_quantities
from textcraft_m5.env import TextCraftEnv, make_task
from textcraft_m5.recipes import World, load_recipes, recipes_digest
from experience_memory.prompt import ACTION_INSTR, FORMAT_REMINDER
from zestaw import BIEGI, WERSJE, bieg_id, komplet, limit, stoi, suma, wolno_zaczac
W = None
class Stoj(Exception): pass
def swiat():
    global W
    if W is None:
        P = Path(D + "AAMR/private/dane-zewnetrzne-2026-11-15/textcraft-1.16.5")
        if recipes_digest(P) != json.load(open(D + "AAMR/private/lab-textcraft-jasny/data/pool_manifest.json"))["recipes_sha256"]: raise RuntimeError("inny zbior przepisow niz w TEXTCRAFT-CLEAR-V1")
        W = World(load_recipes(P))
    return W
def zadanie(u): return make_task(swiat(), u.split("/", 1)[1].replace("_", " "))
def ziarno(u, los, krok, k=0): return int(hashlib.sha256(f"nastepna-gra-pelne|{u}|{los}|{krok}|{k}".encode()).hexdigest()[:12], 16) % 2**31      # to samo we wszystkich pieciu wersjach
def tresc(t, hist, cur, notatka): return base_prompt(t, hist, cur) + (f"\n{notatka}\n" if notatka else "") + ACTION_INSTR + FORMAT_REMINDER
def pytaj(p, u, los, krok, ile=None, seed=None):                              # -> tekst, zetony, powod konca, ile pustych
    zle = None; puste = 0
    for k in range(5):
        if stoi(): raise Stoj
        b = json.dumps({"model": CFG["model"], "messages": [{"role": "user", "content": p}], "temperature": CFG["temperature"], "max_tokens": ile or CFG["max_tokens"], "min_tokens": CFG["min_tokens"], "seed": ziarno(u, los, krok, puste) if seed is None else seed + puste}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(CFG["base_url"] + "/v1/chat/completions", b, {"Content-Type": "application/json"}), timeout=1200) as r: j = json.load(r)
            c = j["choices"][0]; t = c["message"]["content"]
            if t and t.strip(): return t, j["usage"]["completion_tokens"], c["finish_reason"], puste
            puste += 1
        except Exception as e: zle = e; time.sleep(5 * (k + 1))
    if zle: raise RuntimeError(f"serwer: {zle!r}"[:200])
    return "", 0, None, puste
def graj(z, w, los, ruchow=50, pytaj=pytaj):
    t = zadanie(z["u"]); e = TextCraftEnv(swiat(), t, 50, clear=False); cur, _ = e.reset(); hist = []; K = []; n = z["notatki"].get(w); t0 = time.time()
    for krok in range(1, ruchow + 1):
        p = tresc(t, hist, cur, n); txt, zet, fin, puste = pytaj(p, z["u"], los, krok); a, znak = parse_action(txt); hist.append((cur, a)); zla = wrong_quantities(swiat(), a, t)
        cur, _, koniec, inf = e.step(a); K.append({"polecenie": a, "gra": cur, "przyjete": inf["valid"], "zla_ilosc": bool(zla), "odpowiedz": txt, "zetony": zet, "koniec": fin, "znacznik": znak, "puste": puste, "ziarno": ziarno(z["u"], los, krok, puste), "pytanie_sha": suma(p)[:16]})
        if koniec: break
    return {"u": z["u"], "wersja": w, "gra": los, "wygrana": e.won, "krokow": len(K), "zlych_ilosci": sum(k["zla_ilosc"] for k in K), "sekund": round(time.time() - t0), "kroki": K}
def main():
    out, los, b = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], bieg_id(); lim = CFG["max_tokens"] = limit(b)
    if BIEGI.get(out) != los: print("zgoda obejmuje tylko:", BIEGI); return 9
    if glob.glob("WYNIK-*.txt"): print("badanie juz skonczone, bez powtorki"); return 9
    if los != [9] and (open("PROBA.ok").read().strip() if os.path.exists("PROBA.ok") else "") != b: print("brak dobrej proby technicznej dla tego zestawu"); return 9
    raw = open(out, "rb").read() if os.path.exists(out) else b""; i = raw.rfind(b"\n") + 1
    if raw[i:]: open(out, "r+b").truncate(i)
    R = [json.loads(x) for x in raw[:i].decode("utf8").splitlines()]
    if any((r["bieg"], r["limit"]) != (b, lim) for r in R): print("ten plik ma gry z innego biegu"); return 8
    ma = {(r["u"], r["wersja"], r["gra"]) for r in R}; assert len(ma) == len(R)
    Z = [json.loads(x) for x in open("zadania.jsonl", encoding="utf8")]; Z = Z[:2] if los == [9] else Z
    J = []
    for l in los:                                         # najpierw cala gra 1, potem 2 i 3; w srodku blokami po 5 wersji jednego zadania; wynik liczymy dopiero z kompletu
        X = list(Z); rn = random.Random(l); rn.shuffle(X)
        for z in X: V = list(WERSJE); rn.shuffle(V); J += [(z, w, l) for w in V if (z["u"], w, l) not in ma]
    zaczete = {(r["u"], r["gra"]) for r in R}; klodka = threading.Lock()      # blok przerwany dokanczamy najpierw
    J.sort(key=lambda j: (j[0]["u"], j[2]) not in zaczete); zaczete = set()
    print("bieg", b, "zrobione", len(ma), "zostalo", len(J), flush=True); bledy = 0; stanelo = False; swiat()
    def jedna(j):
        with klodka:
            if stoi() or not ((j[0]["u"], j[2]) in zaczete or wolno_zaczac()): raise Stoj
            zaczete.add((j[0]["u"], j[2]))
            with open(out + ".starty", "a", encoding="utf8", newline="\n") as s: s.write(json.dumps({"bieg": b, "u": j[0]["u"], "wersja": j[1], "gra": j[2], "kiedy": time.strftime("%d.%m %H:%M:%S")}) + "\n")      # start bez zapisanej gry = gra przerwana
        return {"bieg": b, "limit": lim, **graj(*j, ruchow=4 if los == [9] else 50)}
    with ThreadPoolExecutor(16) as P, open(out, "a", encoding="utf8", newline="\n") as f:
        for x in as_completed([P.submit(jedna, j) for j in J]):
            try: r = x.result()
            except Stoj: stanelo = True; continue
            except Exception as e: bledy += 1; print("BLAD", repr(e)[:200], flush=True); continue
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
    if stanelo or stoi(): print("STOP:", stoi() or "nowych zadan juz nie zaczynam"); return 4
    if not bledy and (z := komplet([json.loads(l) for l in open(out, encoding="utf8")], out, b)): print("NIEPELNY BIEG:", z); return 5
    print("koniec, bledow", bledy, flush=True); return 5 if bledy else 0
if __name__ == "__main__": os.chdir(H); sys.exit(main())
