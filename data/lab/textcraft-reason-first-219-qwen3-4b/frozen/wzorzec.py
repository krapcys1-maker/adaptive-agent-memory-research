"""60 dawnych wyjasnien z "diagnozy" (stary komunikat), co do ktorych obaj oceniajacy byli zgodni w obu miarach: sprawdzaja, czy ocenianie sie nie zmienilo. Jednorazowo."""
import hashlib, json, random
D = "D:/kordynator/workspace/diagnoza/"; L = lambda f: [json.loads(l) for l in open(D + f, encoding="utf8")]; Q = {q["unit"]: q for q in map(json.loads, open("pytania.jsonl", encoding="utf8")) if q["stare"]}
A, B = [{r["id"]: r for r in L(f)} for f in ("oceny-gpt.jsonl", "oceny-sonnet.jsonl")]; M = {r["id"] for r in L("moje.jsonl")}; X = []; typ = lambda e: "good" if e["verdict"] == "good" else "mixed" if e["kind"] == "mixed" else e["verdict"]
for r in L("wyniki.jsonl"):
    k = hashlib.sha256(f"diagnoza|{r['unit']}|{r['wersja']}|{r['los']}".encode()).hexdigest()[:12]
    if r["wersja"] == "stary" and r["dlaczego"] and k not in M and typ(A[k]) == typ(B[k]): X.append({"miejsce": Q[r["unit"]]["miejsce"], "why": r["dlaczego"], "ocena": typ(A[k])})
g = random.Random("wzorzec"); O = [x for o in ("good", "mixed", "bad") for x in g.sample(sorted((x for x in X if x["ocena"] == o), key=lambda x: (x["miejsce"], x["why"])), 20)]
open("wzorzec.jsonl", "w", encoding="utf8", newline="\n").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in O); print({o: sum(x["ocena"] == o for x in X) for o in ("good", "mixed", "bad", "none")}, len(O))
