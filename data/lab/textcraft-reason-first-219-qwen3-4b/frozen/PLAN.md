# Plan: czy Qwen3-4B trafniej nazywa przyczynę własnego błędu, gdy najpierw rozumuje albo zagląda do przepisu
28.12.2026, przed pierwszą odpowiedzią modelu. Zlecenie właściciela z 28.12: zaprojektować z Atlasem, sprawdzić z Astrą i puścić. Jego karta, ok. godziny, 0 USD.

## Skąd pytanie
Agent zapisuje w pamięci własne wyjaśnienie porażki. W „diagnozie” (28.12) model często podawał złe. Lepiej wypadał po rozumowaniu, ale (1) sam wybierał, czy rozumuje, (2) bez rozumowania pisał prawie trzy razy dłuższe wyjaśnienie, a jedno fałszywe zdanie psuło całą ocenę. Samo nazwanie prawdziwej przeszkody różniło się w tych samych zadaniach tylko o 5 punktów [−5, 15] albo 12 [2, 22], zależnie od oceniającego. Tu o rozumowaniu decyduje los, a wyjaśnienie jest wszędzie tak samo krótkie.

## Materiał
**219 miejsc w 133 zadaniach TextCraft:** 133 miejsca z „diagnozy” i 86 nowych, czyli wszystkie inne przegrane gry, w których model utknął na innym poleceniu. Zapis gry urwany na odmowie, którą model powtarzał najczęściej. Stary komunikat gry. Prawdziwe przyczyny liczy program z „diagnozy” (bez zmian).

## Odpowiedź w trzech krokach
**Krok A, tylko on różni wersje:**
1. **od razu:** nic;
2. **rozumowanie:** model rozumuje krok po kroku, dlaczego gra odmówiła, do 1500 żetonów;
3. **właściwa linia:** przepisuje z listy linię, którą powstaje rzecz z odrzuconego polecenia (podajemy jej nazwę z listy), do 80 żetonów;
4. **inna linia (kontrola):** przepisuje z tej samej listy wskazaną linię bez związku z ruchem, podobnej długości (średnio 46 i 47 znaków).

**Krok B, wszędzie taki sam:** wymuszone `<why>`, jedno zdanie, prośba o najwyżej 25 słów, twardy limit 90 żetonów. **Krok C, wszędzie taki sam:** jedno polecenie. Pytania różnią się tylko zdaniem o kroku A. Gdy skończy się limit kroku A, rozumowanie jest zamykane i model odpowiada, więc nikt nie traci odpowiedzi; podajemy, ile razy tak było.
Wersje 3 i 4 tylko w 157 miejscach, w których właściwa linia jest na liście. Wersje 1 i 2 wszędzie. Po 3 losowania: **2256 odpowiedzi**. Qwen3-4B-Instruct-2507 FP8, temperatura 0,7, kolejność wymieszana.

## Kto ocenia
GPT-6.3 Astra i Claude Sonnet 5.6, osobno, z kartką faktów policzoną z gry i tą samą instrukcją co w „diagnozie”. Widzą tylko zdanie z kroku B, bez wersji i bez kroku A. Każdy spór co do którejkolwiek miary rozstrzygam sam, nie widząc wersji. Czytam też 40 losowych zgodnych ocen (gdyby było ich mniej, wszystkie), nie widząc oceny; jeśli w którejś mierze inaczej ocenię więcej niż 2, czytam wszystkie zgodne. Bez tego program nie wydaje werdyktu. Ukryte są tylko dane o wersji; samo zdanie może ją zdradzić (np. „po przepisaniu”), policzymy takie przypadki.
Wmieszane są: 60 dawnych wyjaśnień o znanej ocenie (20 dobrych, 20 trafnych z nieprawdą, 20 złych; każdy oceniający musi co najmniej 54 ocenić tak jak wtedy, inaczej nie ma werdyktu) oraz gotowa formułka bez czytania zadania („zła ilość” dla „craft”, „nie ma takiej rzeczy” dla „get”).

## Miary
**Główna: nazywa prawdziwą przeszkodę**, czyli co najmniej jedną z tych, które zatrzymały polecenie, nawet jeśli dodaje nieprawdę. Liczona wśród wszystkich odpowiedzi; pusta albo „nie wiem” = nie nazywa.
Trzy porównania na tych samych miejscach, losowanie całych zadań, przedział 98,33%:
- **A. rozumowanie − od razu** (219 miejsc);
- **B. właściwa linia − inna linia** (157): czy pomaga sięgnięcie do źródła, a nie samo pisanie czegoś przedtem;
- **C. rozumowanie − właściwa linia** (157).

LEPIEJ: przedział powyżej zera i różnica co najmniej 10 punktów. GORZEJ: odwrotnie. BEZ DUŻEJ RÓŻNICY: cały przedział między −10 a +10. Inaczej OTWARTE.
LEPIEJ i GORZEJ zmienia się w OTWARTE, gdy (a) nie utrzyma się po odrzuceniu uciętych zdań albo (b) u któregoś z oceniających różnica jest zerowa albo ma znak przeciwny do wyniku. Wynik każdego oceniającego podajemy osobno.

**Jak wolno to nazwać:**
- Gotowa formułka nazywa przeszkodę w ok. 70% miejsc, bo zwykle zła jest ilość. „Trafniej nazywa przyczynę” piszemy więc tylko wtedy, gdy poprawa jest też w 92 miejscach, w których ilość była dobra (34 z linią na liście). Inaczej: „poprawa tylko tam, gdzie zła była ilość”.
- „Pomaga zajrzenie do przepisu” piszemy tylko wtedy, gdy właściwa linia jest też lepsza niż odpowiedź od razu na tych samych miejscach (przedział 95% powyżej zera). Inaczej mogła po prostu zaszkodzić inna linia, bo odciąga uwagę.
- O zapisywaniu całych wyjaśnień mówimy tylko wtedy, gdy poprawa jest też w drugiej mierze (bez nieprawdy).
Z symulacji: przedział ma ok. ±7 punktów w A i ±9 w B i C. Werdykt LEPIEJ przy prawdziwej różnicy 20 punktów pada w ok. 99% przypadków, przy 15 w ok. 91% (A) i 87% (B, C), przy 10 tylko w ok. 45%. Samo „powyżej zera” przy 10 punktach: ok. 75% i 63%.

**Druga, bez werdyktów:** nazywa przeszkodę i nie mówi nieprawdy.
**Obok, bez werdyktów:** polecenie, które naprawia i jest od razu wykonalne; stare i nowe miejsca osobno; „craft” i „get”; jedna przeszkoda; zła ilość i inne przeszkody; każde różne polecenie liczone raz; „inna linia” wobec „od razu”; czy linie przepisano dobrze (źle przepisane zostają w wyniku); gotowa formułka.

## Co z tego wyniknie
To wskazówki do następnej próby, bo nie mierzymy, czy lepsza lekcja poprawia kolejną grę.
- Lepiej po rozumowaniu, także bez nieprawdy: następna próba z lekcjami zapisywanymi po wymuszonym rozumowaniu.
- Pomaga właściwa linia, także wobec odpowiedzi od razu: próba z tanim krokiem „zacytuj źródło” przed lekcją.
- Bez różnicy: o tym, czy warto zapisywać wyjaśnienia tego modelu, mówi sam poziom trafności obok gotowej formułki, a nie brak różnicy.

## Próba przed biegiem
6 miejsc × 4 wersje, inne ziarno, nieliczone. Sprawdza formę: czy krok A naprawdę różni wersje, czy model przepisuje wskazane linie (co najmniej 4 z 6 w obu wersjach, wskazana linia i żadna inna), czy zdanie mieści się w limicie (najwyżej jedno ucięte na wersję). Nie patrzy na trafność.

**Pierwsza próba (28.12, 13:35, zestaw 52cac11a7cf2e08c) zatrzymała badanie, zanim padła pierwsza liczona odpowiedź.** Po znaczniku `<think>` model nie rozumował, tylko podawał jedno zdanie, a w wersji 3 w połowie miejsc przepisał własne odrzucone polecenie. Zmieniliśmy tylko krok A: znaczniki `<reasoning>` i `<line>` oraz nazwę rzeczy w wersji 3 (w wersji 4 była od początku). Nową formę wybraliśmy na 24 miejscach po jednej nieliczonej odpowiedzi, patrząc tylko na długość rozumowania (mediana 157 żetonów) i na to, czy linia jest przepisana (21 i 24 z 24). Odpowiedzi z pierwszej próby przeczytałem, więc widziałem 24 wyjaśnienia; miar i zasad po tym nie zmieniliśmy.

## Czego to nie pokaże
- Jeden model, jedna gra, miejsca wybrane przez to, że model na nich utknął. Nowe miejsca są z tych samych zadań i gier, więc to nie jest niezależne potwierdzenie na innym materiale.
- To wyjaśnienie po fakcie, ze wskazanym ruchem.
- Właściwa linia obok odrzuconego polecenia prawie podaje odpowiedź, gdy błędna jest ilość. Wynik B mówi o sięganiu do źródła, nie o rozumieniu.
- Rozumowanie to też więcej tekstu i czasu. Kontrola „inna linia” jest krótka, więc długości rozumowania nie wyrównuje.
- Rozumowanie kieruje też uwagę drugi raz na ten ruch i może podsunąć kilka przyczyn naraz; jedna trafna wystarcza do głównej miary. Rozumowanie przerwane limitem może z kolei zostawić błędną hipotezę; takie miejsca pokażemy osobno.
- „Inna linia” w 17 ze 157 miejsc ma wspólny składnik z właściwą, co mogło lekko osłabić różnicę B.
- Nie mierzymy, czy trafniejsza przyczyna w pamięci poprawia następną grę.

## Najbliższe prace (podał Atlas; przed cytowaniem otworzę każdą)
arXiv 2505.00212 (GPT-4o szuka winnego kroku w cudzych zapisach; prośba o uzasadnienie pomaga), 2610.25760 (rozumowanie przed ruchem zmniejsza złe polecenia, też u Qwen3-4B; mierzy ruch, nie wyjaśnienie), 2610.22984 (ludzie oznaczali błędne przyczyny w pamięci z porażek), 2612.08648, 2605.29463. Żadna z tych, które przejrzeliśmy, nie odpowiada wprost na to pytanie. To nie dowód, że takiej nie ma.

## Publikacja
Plan po angielsku, z sumami kontrolnymi zamrożonych plików, trafia na GitHub przed pierwszą liczoną odpowiedzią; program sam to sprawdza i bez tego nie ruszy. Program, dane i wynik później, niezależnie od tego, jaki będzie wynik.
