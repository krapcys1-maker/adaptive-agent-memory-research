"""Warianty znacznika akcji w odpowiedziach bez poprawnej akcji (B127) — klasyfikacja, zapis i detektor.

Tło (B127, 2026-12-01): Qwen3-4B-Instruct-2507 w drabinie ALFWorld od V5B (od kiedy jest przypomnienie formatu)
odpowiada czasem SAMYM znacznikiem po hiszpańsku, np. `<acción>go to cabinet 2</acción>` — bez rozumowania, z sensowną
akcją, którą parser (`<action>(.*?)</action>`) odrzuca. Prawie wyłącznie w ramionach z blokiem bez przykładów akcji
(placebo, retrieved_plan), więc zawyża liczniki „bez znacznika” jednych ramion względem innych. Ten moduł:

1. `classify(text)` — kategoria odpowiedzi bez poprawnej akcji (kolejność pierwszeństwa jak w `VARIANTS`):
   `canonical` (para <action>…</action> jest — akcja niedopuszczalna albo pusta), `spanish` (<acción>, także
   z greckim ό/ο i w postaci NFD), `case` (nazwa `action` w innej wielkości liter, z odstępami albo atrybutami:
   <Action>, < action >, <action type="x">), `lookalike` (litery podobne spoza ASCII, np. cyrylickie „а”),
   `prefixed` (≤ 2 znaki przed `action` albo liczba mnoga: <IAction>, <-action>, <aaction>, <actions>), `half`
   (tylko otwarcie albo tylko zamknięcie <action>), `other_tag` (para <x>…</x> innej nazwy, np. <azione>, <动作>;
   bez <think>/<tool_call>), `none` (brak znacznika).
2. `ResponseLog` — wzorzec dla INSTRUMENTU (czysta biblioteka standardowa; instrument spoza repozytorium kopiuje ten
   plik i przypina jego sha): każdy krok bez poprawnej akcji zwiększa licznik `tag_variant_<kategoria>` (dokładnie,
   na każdym kroku) i zapisuje PEŁNĄ surową odpowiedź (`invalid_responses`) w limicie: odpowiedź ≤ 4000 znaków
   (dłuższa: początek + koniec), epizod ≤ 32 000 bajtów zapisu JSON (`ensure_ascii`, więc znak spoza ASCII liczy się
   jak w pliku). Nadwyżka jest liczona (`invalid_responses_dropped`), nie gubiona po cichu; liczniki zostają dokładne.
   Rozmiar: ≤ 32 kB na epizod, czyli ≤ ~20 MB na 618 epizodów. Surowe rekordy są PRYWATNE (kopia w części prywatnej
   AAMR); publiczna tabela per jednostka (`export._per_unit_table`) bierze tylko metryki liczbowe, więc tekstów
   odpowiedzi nie publikuje.
3. `summarize(records)` — per ramię: liczby wariantów, epizody z wariantem, szacunek utraconych kroków i ustalenia
   (`findings`) dla wariantów, które niosą sensowną akcję w złym znaczniku (`RECOVERABLE`). Źródło per epizod, od
   najdokładniejszego: liczniki `tag_variant_*` → pełne `invalid_responses` (kompletne, gdy `dropped` = 0) →
   `invalid_samples` (≤3 próbki, ostatnie 160 znaków; wtedy liczby są SZACUNKIEM: udział wariantu wśród próbek bez
   pary × `invalid_no_action_tag`, nie mniej niż liczba zaobserwowanych próbek). Ustalenie powstaje, gdy wariant ma
   ≥ `VARIANT_MIN_TEXTS` tekstów łącznie i ≥ `VARIANT_STEP_SHARE_MIN` kroków w którymś ramieniu; flaga `imbalanced`, gdy
   różnica między ramionami ≥ `VARIANT_ARM_GAP_MIN` i ramię z największym udziałem ma ≥ `VARIANT_MIN_TEXTS` tekstów.

Tylko opis i detektor: moduł niczego nie blokuje i nie zmienia parsera. Tolerancja parsera dla wariantów to decyzja
przed następnym programem (jednakowo dla wszystkich ramion, zapisana przed danymi). Testy:
`tests/test_autolab_action_tag.py`.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict

VARIANTS = ("canonical", "spanish", "case", "lookalike", "prefixed", "half", "other_tag", "none")
# warianty z akcją w złym znaczniku: parser odrzucił odpowiedź, choć model wskazał akcję
RECOVERABLE = ("spanish", "case", "lookalike", "prefixed")
COUNTER_PREFIX = "tag_variant_"
COUNTERS = tuple(COUNTER_PREFIX + v for v in VARIANTS)
# wersja reguł `classify` emitowana przez ResponseLog (tekst — nie trafia do tabel liczbowych); `summarize` zgłasza
# mieszane wersje (instrument kopiuje ten plik, więc reguły mogą się rozjechać między programami)
RULES_VERSION = "b127-1"

INVALID_RESPONSE_MAX_CHARS = 4000                  # jedna odpowiedź: dłuższa = początek + koniec (koniec niesie znacznik)
INVALID_RESPONSES_MAX_BYTES_PER_EPISODE = 32000    # bajty zapisu JSON; dalsze odpowiedzi tylko liczone
VARIANT_STEP_SHARE_MIN = 0.005                     # ustalenie: wariant ≥ 0,5% kroków ramienia …
VARIANT_ARM_GAP_MIN = 0.005                        # … „nierównowaga”: różnica między ramionami ≥ 0,5 pp kroków
VARIANT_MIN_TEXTS = 5                              # poniżej — pojedyncze przypadki, bez ustalenia

_CANON = re.compile(r"<action>(.*?)</action>", re.S)
# ograniczone powtórzenia odstępów: bez kwadratowego nawracania na zdegenerowanych odpowiedziach („<” + tysiące spacji)
_SPANISH = re.compile(r"<\s{0,8}/?\s{0,8}acci[oóòöôόοό]n\s{0,8}>", re.I)
# znacznik: nazwa (bez spacji i ukośnika) i opcjonalne atrybuty
_TAG = re.compile(r"<\s{0,8}(/?)\s{0,8}([^\s<>/=\"']{1,24})((?:\s[^<>]{0,80})?)>")
# ≤ 2 znaki ASCII niebędące literą albo jedna litera przed `action`, opcjonalnie liczba mnoga: IAction, -action, aaction,
# actions (także faction — rzadkie, akceptowane). NIE reaction/no_action ani nazwy z obcymi znakami (<动作action> →
# other_tag: szkielet zastępuje je „?”, którego klasa prefiksu nie dopuszcza)
_PREFIXED = re.compile(r"^(?:[^a-z?]{1,2}|[a-z])?actions?$")
_NOT_ACTION = frozenset({"think", "thinking", "tool_call", "reasoning", "answer", "br", "p"})
# znaki łudząco podobne do liter „action” (cyrylica, greka, łacina bez kropki); po casefold, więc małe litery
_CONFUSABLE = str.maketrans({"а": "a", "с": "c", "т": "t", "і": "i", "о": "o", "ο": "o", "ό": "o", "α": "a",
                             "ι": "i", "ı": "i", "τ": "t", "ɑ": "a"})


def _skeleton(name: str) -> str:
    """Nazwa znacznika sprowadzona do ASCII: znaki formatujące (zerowej szerokości) usunięte, casefold, podobne litery →
    łacińskie, znaki diakrytyczne usunięte, pozostałe znaki spoza ASCII → „?” (nie znikają, więc <动作action> nie
    udaje <action>)."""
    name = "".join(c for c in name if unicodedata.category(c) != "Cf")
    s = unicodedata.normalize("NFKC", name).casefold().translate(_CONFUSABLE)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return "".join(c if c.isascii() else "?" for c in s)


def classify(text) -> str:
    """Kategoria odpowiedzi (albo jej końcówki) bez poprawnej akcji; wartość spoza `str` → `none`."""
    if not isinstance(text, str) or not text:
        return "none"
    if _CANON.search(text):
        return "canonical"
    text = unicodedata.normalize("NFC", text)
    if _SPANISH.search(text):
        return "spanish"
    tags = [(m.group(0), m.group(1), m.group(2)) for m in _TAG.finditer(text)]
    if any(n.casefold() == "action" and raw not in ("<action>", "</action>") for raw, _s, n in tags):
        return "case"
    if any(n.casefold() != "action" and _skeleton(n) == "action" for _r, _s, n in tags):
        return "lookalike"
    if any(n.casefold() != "action" and _PREFIXED.match(_skeleton(n)) for _r, _s, n in tags):
        return "prefixed"
    if "<action>" in text or "</action>" in text:
        return "half"
    opened = {n.casefold() for _r, s, n in tags if not s and n.casefold() not in _NOT_ACTION}
    if any(s and n.casefold() in opened for _r, s, n in tags):
        return "other_tag"
    return "none"


def cut_text(text: str, limit: int = INVALID_RESPONSE_MAX_CHARS) -> tuple[str, bool]:
    """(tekst, czy_ucięty): do `limit` znaków bez zmian; dłuższy = ćwierć limitu z początku + reszta z końca i znacznik
    z liczbą faktycznie pominiętych znaków (koniec odpowiedzi niesie znacznik akcji, początek — język i tryb)."""
    text = text if isinstance(text, str) else ""
    limit = max(64, int(limit))
    if len(text) <= limit:
        return text, False
    head = limit // 4
    room = limit - head - 40                       # 40 znaków na znacznik pominięcia (z zapasem na liczbę)
    tail = max(0, room)
    marker = f"\n[… pominięto {len(text) - head - tail} znaków …]\n"
    return text[:head] + marker + (text[-tail:] if tail else ""), True


def _json_bytes(x) -> int:
    return len(json.dumps(x).encode("utf-8"))


class ResponseLog:
    """Zapis kroków bez poprawnej akcji w jednym epizodzie (wzorzec dla instrumentu; tylko biblioteka standardowa).

    Użycie w pętli epizodu: `log.add(text, step, finish_reason)` dla KAŻDEGO kroku, w którym parser nie dał akcji
    dopuszczalnej; na końcu `metrics.update(log.metrics())`. Liczniki `tag_variant_*` są dokładne (każdy krok); pełne
    odpowiedzi — w limicie `max_chars` na odpowiedź i `max_episode_bytes` (bajty zapisu JSON listy, z separatorami)
    na epizod. Odpowiedź, która nie mieści się w pozostałym miejscu, jest skracana (połowienie limitu do 256 znaków),
    a dopiero potem liczona w `invalid_responses_dropped`; krótsza późniejsza może się jeszcze zmieścić (zapis nie musi
    być prefiksem epizodu — każdy wpis ma `step`)."""

    def __init__(self, max_chars: int = INVALID_RESPONSE_MAX_CHARS,
                 max_episode_bytes: int = INVALID_RESPONSES_MAX_BYTES_PER_EPISODE):
        self.max_chars, self.max_episode_bytes = int(max_chars), int(max_episode_bytes)
        self.counts: Counter = Counter()
        self.responses: list[dict] = []
        self.dropped = 0
        self._used = 2                       # nawiasy listy

    def add(self, text, step, finish_reason=None) -> str:
        v = classify(text)
        self.counts[v] += 1
        s = text if isinstance(text, str) else ""
        limit = self.max_chars
        while True:
            body, was_cut = cut_text(s, limit)
            entry = {"step": step if isinstance(step, int) and not isinstance(step, bool) else None, "variant": v,
                     "chars": len(s), "cut": was_cut,
                     "finish_reason": finish_reason if isinstance(finish_reason, str) else None, "text": body}
            size = _json_bytes(entry) + 2            # separator „, ” w liście
            if self._used + size <= self.max_episode_bytes:
                self._used += size
                self.responses.append(entry)
                return v
            if limit <= 256 or len(s) <= 256:
                self.dropped += 1
                return v
            limit = max(256, limit // 2)

    def metrics(self) -> dict:
        return {**{COUNTER_PREFIX + v: int(self.counts.get(v, 0)) for v in VARIANTS},
                "tag_variant_rules": RULES_VERSION,
                "invalid_responses": list(self.responses), "invalid_responses_dropped": int(self.dropped)}


def _int(x):
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def episode_variants(rec: dict) -> dict:
    """Warianty jednego epizodu: {"source", "exact", "counts", "texts", "untagged"}.

    `counts` — liczby wariantów (dokładne przy źródle `counters` i kompletnych `responses`, inaczej liczby PRÓBEK);
    `untagged` — `invalid_no_action_tag` (kroki bez pary znaczników; obejmuje odpowiedzi ucięte)."""
    m = rec.get("metrics") if isinstance(rec, dict) else None
    m = m if isinstance(m, dict) else {}
    untagged = _int(m.get("invalid_no_action_tag"))
    if any(_int(m.get(c)) is not None for c in COUNTERS):
        counts = Counter({v: _int(m.get(COUNTER_PREFIX + v)) or 0 for v in VARIANTS})
        rules = m.get("tag_variant_rules")
        return {"source": "counters", "exact": True, "counts": counts, "texts": sum(counts.values()),
                "untagged": untagged, "rules": rules if isinstance(rules, str) else None}
    resp = m.get("invalid_responses")
    if isinstance(resp, list):
        # zapisana kategoria wygrywa (tekst mógł być ucięty w środku); pusta lista = epizod bez takich kroków
        cats = [r["variant"] if isinstance(r, dict) and r.get("variant") in VARIANTS
                else classify(r.get("text") if isinstance(r, dict) else r) for r in resp]
        dropped = _int(m.get("invalid_responses_dropped")) or 0
        return {"source": "responses", "exact": not dropped, "dropped": dropped,
                "counts": Counter(cats), "texts": len(cats), "untagged": untagged}
    samples = m.get("invalid_samples")
    samples = [s for s in samples if isinstance(s, str)] if isinstance(samples, list) else []
    counts = Counter(classify(s) for s in samples)
    return {"source": "samples" if samples else "brak", "exact": False, "counts": counts, "texts": len(samples),
            "untagged": untagged}


def _lost(ep: dict, variant: str, pooled_share: float | None) -> float:
    """Kroki z wariantem w epizodzie: dokładnie (liczniki/pełne odpowiedzi) albo szacunek z próbek — nie mniej niż
    liczba zaobserwowanych tekstów z wariantem (licznik `invalid_no_action_tag` może być brakiem albo zerem)."""
    seen = float(ep["counts"].get(variant, 0))
    if ep["exact"]:
        return seen
    if ep["source"] == "responses":           # część odpowiedzi pominięta w zapisie: proporcja zapisanych
        return seen * (ep["texts"] + ep["dropped"]) / ep["texts"] if ep["texts"] else 0.0
    u = ep["untagged"] or 0
    nocanon = sum(n for k, n in ep["counts"].items() if k != "canonical")
    est = u * seen / nocanon if nocanon else u * (pooled_share or 0.0)
    return max(est, seen)


def summarize(records) -> dict:
    """Warianty znacznika per ramię i ustalenia detektora (rekordy z błędem, bez ramienia albo kontroli pozytywnej —
    pominięte). Progi liczone z wartości niezaokrąglonych; zaokrąglenie tylko w zwracanych liczbach."""
    by_arm: dict = defaultdict(list)
    for r in records or ():
        # kontrola pozytywna ma `control` = "positive"; fałszywe wartości (False, "", None) to zwykłe epizody
        if not isinstance(r, dict) or r.get("error") or r.get("arm") is None or r.get("control"):
            continue
        m = r.get("metrics") if isinstance(r.get("metrics"), dict) else {}
        ep = episode_variants(r)
        ep["steps"] = _int(m.get("steps")) or 0
        ep["solved"] = r.get("solved") is True
        by_arm[str(r["arm"])].append(ep)
    arms, raw_rates = {}, {}
    rules_versions = sorted({e.get("rules") or "?" for es in by_arm.values() for e in es if e["source"] == "counters"})
    for arm, eps in sorted(by_arm.items()):
        counts = sum((e["counts"] for e in eps), Counter())
        exact_counts = sum((e["counts"] for e in eps if e["exact"]), Counter())
        sample_counts = sum((e["counts"] for e in eps if not e["exact"]), Counter())
        steps = sum(e["steps"] for e in eps)
        sources = Counter(e["source"] for e in eps)
        # udział zbiorczy tylko z epizodów szacowanych (nie miesza kroków z próbkami)
        nocanon_pool = sum(n for k, n in sample_counts.items() if k != "canonical")
        lost, eps_with, solved_with, rr = {}, {}, {}, {}
        for v in RECOVERABLE:
            pooled = sample_counts.get(v, 0) / nocanon_pool if nocanon_pool else None
            lv = sum(_lost(e, v, pooled) for e in eps)
            lost[v] = round(lv, 1)
            # udział tylko z epizodów ze znaną liczbą kroków (inaczej licznik bez mianownika zawyża udział)
            lk = sum(_lost(e, v, pooled) for e in eps if e["steps"])
            rr[v] = lk / steps if steps else None
            hit = [e for e in eps if e["counts"].get(v, 0)]
            eps_with[v], solved_with[v] = len(hit), sum(1 for e in hit if e["solved"])
        raw_rates[arm] = rr
        arms[arm] = {"episodes": len(eps), "steps": steps, "texts": sum(e["texts"] for e in eps),
                     "exact": bool(eps) and all(e["exact"] for e in eps), "sources": dict(sorted(sources.items())),
                     "counts": {v: counts.get(v, 0) for v in VARIANTS},
                     "counts_exact_steps": {v: exact_counts.get(v, 0) for v in VARIANTS},
                     "counts_samples": {v: sample_counts.get(v, 0) for v in VARIANTS},
                     "untagged_steps": sum(e["untagged"] or 0 for e in eps),
                     "episodes_without_steps": sum(1 for e in eps if not e["steps"]),
                     "episodes_with": eps_with, "solved_with": solved_with,
                     "lost_steps": lost,
                     "lost_per_step": {v: (None if rr[v] is None else round(rr[v], 4)) for v in RECOVERABLE}}
    findings = []
    for v in RECOVERABLE:
        rates = {a: rr[v] for a, rr in raw_rates.items() if rr[v] is not None}
        texts = sum(s["counts"][v] for s in arms.values())
        if not rates or texts < VARIANT_MIN_TEXTS:
            continue
        hi_arm = max(rates, key=lambda a: (rates[a], a))
        lo_arm = min(rates, key=lambda a: (rates[a], a))
        if rates[hi_arm] < VARIANT_STEP_SHARE_MIN:
            continue
        gap = rates[hi_arm] - rates[lo_arm]
        # nierównowaga wymaga też co najmniej VARIANT_MIN_TEXTS tekstów w ramieniu z największym udziałem (pojedyncze
        # kroki w małym ramieniu to szum)
        imbalanced = (len(rates) > 1 and gap >= VARIANT_ARM_GAP_MIN
                      and arms[hi_arm]["counts"][v] >= VARIANT_MIN_TEXTS)
        estimated = not all(arms[a]["exact"] for a in rates)
        findings.append({"id": f"anatomia:znacznik:{v}", "variant": v, "texts": texts,
                         "per_step": {a: round(x, 4) for a, x in sorted(rates.items())},
                         "max_arm": hi_arm, "min_arm": lo_arm, "gap": round(gap, 4),
                         "imbalanced": imbalanced, "estimated": estimated,
                         "note": (f"wariant znacznika `{v}`: parser odrzucił akcję w ~{100 * rates[hi_arm]:.1f}% kroków "
                                  f"ramienia {hi_arm} wobec ~{100 * rates[lo_arm]:.1f}% w {lo_arm}"
                                  + ((" — prawdopodobna NIERÓWNOWAGA między ramionami: liczniki formatu i część "
                                      "różnicy wyników mogą być artefaktem parsera" if estimated else
                                      " — NIERÓWNOWAGA między ramionami: liczniki formatu i część różnicy wyników "
                                      "mogą być artefaktem parsera") if imbalanced
                                     else " — bez stwierdzonej nierównowagi między ramionami")
                                  + (" (szacunek z próbek)" if estimated else ""))})
    return {"rules": {"variants": list(VARIANTS), "recoverable": list(RECOVERABLE), "version": RULES_VERSION,
                      "VARIANT_STEP_SHARE_MIN": VARIANT_STEP_SHARE_MIN, "VARIANT_ARM_GAP_MIN": VARIANT_ARM_GAP_MIN,
                      "VARIANT_MIN_TEXTS": VARIANT_MIN_TEXTS},
            "instrument_rules": rules_versions,
            "mixed_rules": any(v != RULES_VERSION for v in rules_versions),
            "arms": arms, "findings": findings}


def render_md(summary: dict | None) -> list[str]:
    """Sekcja raportu (wiersze Markdown) albo pusta lista, gdy nie ma czego pokazać."""
    if not summary or not summary.get("arms"):
        return []
    # (błąd detektora pokazuje failures.render_md — tu tylko poprawne podsumowanie)
    arms = summary["arms"]
    est = any(not s["exact"] for s in arms.values())
    out = ["## Warianty znacznika akcji (B127)", "",
           "Odpowiedzi bez poprawnej akcji według znacznika (`action_tag.py`). "
           + ("Źródło w części epizodów to `invalid_samples` (≤3 próbki, końcówka 160 znaków): kolumny wariantów to "
              "wtedy liczby PRÓBEK, a utracone kroki — SZACUNEK (udział wariantu wśród próbek bez pary × "
              "`invalid_no_action_tag`)." if est
              else "Źródło: dokładne liczniki/pełne odpowiedzi instrumentu (kolumny wariantów = kroki).")
           + (" Przy źródłach mieszanych w ramieniu kolumny wariantów sumują kroki (dokładne) i próbki "
              "(`counts_exact_steps` / `counts_samples` osobno w danych)." if any(
                  s["counts_exact_steps"] != s["counts"] and any(s["counts_exact_steps"].values())
                  for s in arms.values()) else "")
           + (f" Uwaga: wersje reguł klasyfikacji w instrumencie {summary.get('instrument_rules')} różnią się od "
              f"koordynatora ({RULES_VERSION})." if summary.get("mixed_rules") else ""), "",
           "| Ramię | epizody | kroki | teksty | " + " | ".join(VARIANTS)
           + " | utracone kroki (spanish/case/lookalike/prefixed) | na krok | epizody z `spanish` (rozwiązane) |",
           "|---|---:|---:|---:|" + "---:|" * len(VARIANTS) + "---|---|---|"]
    for a, s in arms.items():
        lost = "/".join(f"{s['lost_steps'][v]:g}" for v in RECOVERABLE)
        tot = sum(s["lost_steps"].values())
        per = f"{100 * tot / s['steps']:.2f}%" if s["steps"] else "—"
        out.append(f"| {a} | {s['episodes']} | {s['steps']} | {s['texts']} | "
                   + " | ".join(str(s["counts"][v]) for v in VARIANTS)
                   + f" | {lost} | {per} | {s['episodes_with']['spanish']} ({s['solved_with']['spanish']}) |")
    out.append("")
    if summary.get("findings"):
        out += ["**Ustalenia detektora:**", ""]
        out += [f"- `{f['id']}`: {f['note']}" for f in summary["findings"]]
    else:
        out.append("Ustalenia detektora: brak (żaden wariant z akcją w złym znaczniku nie przekracza progu).")
    out.append("")
    return out
