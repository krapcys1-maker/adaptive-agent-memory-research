"""Sposoby pokazania tych samych notatek. Miedzy wersjami rozni sie tylko opis w nawiasie przed zdaniem, a w trzech wersjach kontrolnych kolejnosc, zamiana dat albo brak ostatniej notatki."""
import calendar, datetime as D, re
WERSJE = ("bez_dat", "zapisano", "mowi", "zrodlo", "obie_daty", "obie_same", "zamienione", "obie_opozn", "zapisano_kol", "obie_kol", "bez_uwagi", "fragmenty")
NAGLOWEK = "Notes made while the story went on."; NIEWIADOMO = "an unknown date"
def dzien(ksiazka, napis):                                 # "Tuesday 16 June" -> data; hotel: X-XII 2025, potem 2026; press: caly 2025. Dzien tygodnia musi sie zgadzac
    t, d, m = napis.split(); mies = list(calendar.month_name).index(m); r = 2026 if ksiazka == "hotel" and mies < 10 else 2025; x = D.date(r, mies, int(d))
    if x.strftime("%A") != t: raise ValueError(napis)
    return x
def ladnie(x): return f"{x.day} {calendar.month_name[x.month]} {x.year}"
def miesiac(t):                                            # "2025-10-17" albo "2025-10" -> "October 2025"; "2023" -> "2023". Miesiac wszedzie, zeby dokladnosc zapisu nie zdradzala prawdy
    return NIEWIADOMO if t is None else t if re.fullmatch(r"\d{4}", t) else f"{calendar.month_name[int(t[5:7])]} {t[:4]}"
def stan_na(ksiazka, n): return miesiac(dzien(ksiazka, n["date"]).isoformat() if n["true_on"].strip().lower() == "same day" else n["true_on_date"])
def linia(ksiazka, n, w, na=None):
    z = "written down on " + ladnie(dzien(ksiazka, n["date"])); op = dict(bez_dat=None, zapisano=z, mowi=f"{z}; from {n['who']}", zrodlo=f"{z}; from {n['who']}: {n['basis']}", obie=f"{z}; information from {na}")[w]
    return "- " + (f"[{op}] " if op else "") + n["fact"]
def material(ksiazka, N, w, daty=None, kol=None):          # daty: gotowe "na kiedy" dla kazdej notatki; kol: kolejnosc pokazania
    p = "obie" if w in ("obie_daty", "obie_same", "zamienione", "obie_opozn", "obie_kol") else "zapisano" if w in ("zapisano_kol", "bez_uwagi") else w; d = daty or [stan_na(ksiazka, n) for n in N]
    if w == "zamienione": d = d[:-2] + [d[-1], d[-2]]
    L = [linia(ksiazka, n, p, a) for n, a in zip(N, d)]; L = L[:-1] if w == "bez_uwagi" else [L[i] for i in kol] if w.endswith("_kol") else L; return NAGLOWEK + "\n\n" + "\n".join(L)
def opozniona(ksiazka, N):                                 # sztuczna data dla prawdziwej zmiany: miesiac przed zapisaniem, ale wciaz po poprzedniej notatce; None, gdy nie ma miejsca
    m = lambda x: x.year * 12 + x.month - 1; a, b = (m(dzien(ksiazka, n["date"])) for n in N[-2:]); return None if b - a < 2 else miesiac(f"{(b - 1) // 12}-{(b - 1) % 12 + 1:02d}")
PYTANIE_O_DATE = ("Below is a passage from a story, with the day on which it takes place, and one statement that is made or reported in it.\n\nPassage, {dzien}\n\n{tekst}\n\nStatement: {fakt}\n\n"
    "From which month does the information behind this statement date? If somebody sees, does, decides or is told it at the time of the passage, give the month of the passage. "
    "If somebody relies on an earlier visit, a memory, or an old letter, list or timetable, give the month of that visit or document, even if it is only being read out now. Estimate the month if the passage gives only a season. "
    "Return exactly one line starting with 'As of' followed by a colon, a space and the month and year, or only the year, or 'As of: unknown'.")
MIES = "|".join(calendar.month_name[1:]); ZLA = "ZLA POSTAC"
def odczytaj(t):                                           # -> "June 2026", "2023", NIEWIADOMO albo ZLA; cala odpowiedz musi miec zadana postac; dopisany dzien wolno, gdy jest taki w kalendarzu; pogrubic wolno tylko "As of:" albo calosc
    t = t.strip(); t = t[2:-2] if re.fullmatch(r"\*\*[^*]+\*\*", t) else re.sub(r"^\*\*As of:\*\* ", "As of: ", t)
    m = re.fullmatch(rf"As of: (?:(unknown)|(?:([1-9]|[12]\d|3[01]) )?({MIES}) (20[12]\d)|(20[12]\d))\.?", t)
    if not m or int(m[4] or m[5] or 2026) > 2026 or m[2] and int(m[2]) > calendar.monthrange(int(m[4]), MIES.split("|").index(m[3]) + 1)[1]: return ZLA
    return NIEWIADOMO if m[1] else f"{m[3]} {m[4]}" if m[3] else m[5]
def odczytaj_date(t): return NIEWIADOMO if odczytaj(t) == ZLA else odczytaj(t)      # to trafia do notatki
