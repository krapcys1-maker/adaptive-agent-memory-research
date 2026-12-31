# Pełne badanie „następna gra”: czy do notatki warto dopisać prawdziwą przyczynę błędu? (plan z 29.12.2026, przed pierwszą grą)

**Zgoda właściciela (29.12, 6:53, u Atlasa): „Tak, pełne badanie”** na pytanie o pięć wersji notatki i około 37 godzin grania na jego karcie, rozłożone na noce. Bez kosztów, bez powtórki. O publikacji osobno. **29.12 rano: badanie nie wchodzi do obecnego preprintu; plan i wynik prowadzimy osobno.** **29.12 ok. 16:46 właściciel zdjął ograniczenie do nocy** („nie nie ma takiej zasady ze karta w dzien wolna”): gramy bez przerw, o każdej porze. Liczba gier, teksty, reguły liczenia i limit bez zmian; zmiana zapisana przed pierwszą grą.

## Pytanie
Agent podał złą ilość, potem znalazł polecenie, które zadziałało. Czy w NASTĘPNEJ grze, przy innej rzeczy, zapisana prawdziwa przyczyna błędu daje więcej niż (a) obojętne zdanie, (b) sama reguła bez słowa o błędzie, (c) fałszywa przyczyna?

## Gra i model
Jak w próbie z 28.12 (`workspace/nastepna-gra`, pliki nietknięte): TextCraft, stary ogólny komunikat gry, najwyżej 50 ruchów, Qwen3-4B-Instruct-2507 (FP8), temperatura 0,7. Notatka stoi w każdym ruchu w tym samym miejscu. Ziarna są nowe, te same we wszystkich pięciu wersjach.

## Pięć wersji
Wspólne trzy linie: złe polecenie i odpowiedź gry, dobre polecenie. Różni się tylko ostatnie zdanie:
1. **brak** – bez notatki.
2. **obojętna** – „Both commands were written in the same earlier game, which was played some time before the one that you are playing now.”
3. **reguła** – „In every craft command, the amounts have to be those of the item's crafting command or a whole multiple of them.”
4. **prawdziwa** – „The first command was refused because its amounts were not those of the item's crafting command or a whole multiple of them.”
5. **fałszywa** – „The first command was refused because the inventory did not hold enough of the ingredients yet, although all the amounts were right.”

W każdym zadaniu notatki 2–5 mają tyle samo tokenów modelu (`zetony.py`: 76 z 76).

## Zadania i źródła (`zrodla.py`, `material.py`; wszystko w `NOTATKI.md`)
- 76 zadań: wszystkie z 96 dawniej przegranych z co najmniej 3 złymi ilościami, których nie było w próbie. Gier z próby nie wliczamy.
- Źródło notatki: inne zadanie, inna rzecz, żadnego wspólnego przepisu; liczby ani z dobrego, ani ze złego polecenia nie pasują do niczego, co trzeba zrobić w nowym zadaniu. W chwili błędu w plecaku było dość składników i na wpisane polecenie, i na całą porcję z przepisu, więc „za mało składników” jest fałszem w obu znaczeniach.
- Rzeczy ze źródeł jest 39: 37 trafia do dwóch zadań, 2 do jednego. Dlatego obok głównego przedziału podajemy drugi, w którym losujemy całe grupy zadań ze wspólną rzeczą.
- W 41 z 76 notatek dobre polecenie ma te same składniki co złe i zmienia tylko liczbę wyrobu.

## Limit długości odpowiedzi
**2048 tokenów we wszystkich wersjach, jak w próbie** (plik `LIMIT`, część zatwierdzonego zestawu). W próbie ucięło się 4% odpowiedzi bez notatki i 15–24% z notatką; ucięta odpowiedź bez pełnego polecenia to stracony ruch. Dlatego podajemy liczbę uciętych w każdej wersji, a porównania z wersją „brak” są tylko opisem.

Jeżeli właściciel przed pierwszą grą zgodzi się na maksymalnie 45 godzin, plik `LIMIT` dostaje słowo „kontrola” i zestaw jest zatwierdzany od nowa. Wtedy `limit.py` bierze 100 uciętych pytań z próby (po 25 z każdej wersji) i zadaje je jeszcze raz z tym samym ziarnem i limitem 4096. Co najmniej 80 ze 100, i co najmniej 15 z 25 w każdej wersji, kończy się samo i ma polecenie → 4096 dla wszystkich wersji; inaczej 2048. Po pierwszej grze limitu nie zmieniamy.

## Ile gier i kiedy
76 zadań × 5 wersji × 3 gry = **1140 gier**, 16 naraz, najniższy priorytet procesora. Bez przerw, w dzień i w nocy, około 37 godzin. Serwer modelu zamyka się sam, gdy zniknie program, który go włączył. Po awarii badanie wznawia się samo najpóźniej po około 10 minutach. Kolejność: gra 1, potem 2, potem 3 (na styku mogą się na chwilę nałożyć); wewnątrz blokami po pięć wersji jednego zadania, w losowej kolejności. Po przerwie (awaria, `STOP`, wyłączenie komputera) niedokończone bloki mają pierwszeństwo. Przerwana gra jest grana od początku, z tymi samymi ziarnami. Każdy start zapisujemy, więc przy wyniku podamy, ile gier przerwano w każdej wersji.

Wyników nie liczymy ani nie podglądamy przed kompletem; w ciągu badania patrzymy tylko na liczbę gier i awarie. Najpierw próba techniczna (2 zadania × 5 wersji po 4 ruchy). Przed policzeniem wyniku każda gra jest odtwarzana od nowa i porównywana co do ruchu.

## Co liczymy (`analiza.py`)
Jedna liczba na zadanie: średnia z 3 gier jednej wersji minus średnia drugiej. Przedział 95% z rozkładu t po 76 zadaniach; p z losowej zamiany znaków.
- **Główne porównanie:** wygrane do 50. ruchu, prawdziwa − obojętna. Pokazane tylko wtedy, gdy powyżej zera leżą oba przedziały: zwykły i ten, w którym losujemy całe grupy zadań ze wspólną rzeczą w źródle. Gdy się rozejdą, piszemy „nie pokazane” i podajemy oba.
- **Drugie, razem 4, z poprawką Holma:** prawdziwa − reguła i prawdziwa − fałszywa, każde dla wygranych i dla złych ilości na grę.
- **Do odczytu, razem 2, z osobną poprawką Holma:** reguła − obojętna i fałszywa − obojętna, wygrane.
- **Tylko opis:** każda notatka wobec braku, ucięte odpowiedzi, pierwsza próba z dobrymi składnikami na każdą rzecz, zadania z tymi samymi składnikami i pozostałe.

Złe ilości liczy `ilosci.py`, odporny na literówki w nazwach (na próbie daje te same liczby co niezależny licznik Atlasa: 20,7 / 16,0 / 10,9 / 18,9).

**Czego można się spodziewać po tej wielkości:** z rozrzutu w próbie wychodzi, że główną różnicę ok. 10 pkt wykryjemy z szansą 80%. Różnice prawdziwa − reguła i prawdziwa − fałszywa mogą być mniejsze; wtedy uczciwy wynik brzmi „nie rozstrzygnięte”, nie „równe”.

## Jak czytamy wynik i co robimy dalej
Każde porównanie ma jedną z trzech ocen: lepiej, gorzej, nie pokazane. Główne jest pokazane, gdy oba przedziały leżą po tej samej stronie zera. Pozostałe są pokazane, gdy p po poprawce jest poniżej 0,05 i przedział losujący źródła omija zero. Z tych ocen program składa zdania i decyzję (`odczyt` w `analiza.py`; w próbie na sucho sprawdzone wszystkie 486 układów ocen).

Porównujemy pięć konkretnych tekstów. Piszemy więc „zdanie z prawdziwą przyczyną”, a nie „wiedza o przyczynie”.

Decyzję daje pierwszy pasujący wiersz od góry. „W granicach 10 pkt” znaczy: cały zwykły przedział leży między −10 a +10 pkt.

| Wynik | Decyzja |
|---|---|
| 1. zdanie z przyczyną bije obojętne i regułę | zapisujemy zdanie z przyczyną; następne pytanie: czy pomaga przyczyna zapisana przez samego agenta |
| 2. reguła bije obojętne, a zdanie z przyczyną jest od niej gorsze, albo różni się w granicach 10 pkt, albo samo nie bije obojętnego | wystarczy krótka reguła |
| 3. zdanie z przyczyną bije obojętne, ale przegrywa z regułą, a przewagi reguły nad obojętnym nie pokazano | bez zmiany zaleceń; piszemy obie rzeczy |
| 4. zdanie z przyczyną bije obojętne, z regułą nierozstrzygnięte | bez zmiany zaleceń |
| 5. bije tylko fałszywe | bez zaleceń, najpierw czytamy gry |
| 6. nic nie bije obojętnego | kończymy ten kierunek dla tego modelu |

Do tego dopisujemy, niezależnie od decyzji:

| Wynik | Zdanie |
|---|---|
| fałszywe i prawdziwe biją obojętne, prawdziwe nie bije fałszywego | „pomaga zdanie o ilościach, nie pokazaliśmy, że musi być prawdziwe”; nie mamy podstaw, żeby wymagać sprawdzania przyczyny. To nie dowód, że prawda nie ma znaczenia |
| fałszywe i prawdziwe biją obojętne, prawdziwe bije też fałszywe | „zdanie o błędzie pomaga, a prawdziwe pomaga bardziej” |
| fałszywe gorsze od obojętnego | przyczynę wolno zapisać dopiero, gdy potwierdzi ją gra |

O szkodzie od fałszywego zdania piszemy tylko wtedy, gdy samo wypadło gorzej od obojętnego. Próg 10 pkt to najmniejsza różnica, jaką to badanie wykrywa z szansą 80%; mniejszej nie nazywamy równością.

P w głównym porównaniu jest tylko kontrolą. Gdy przedziały pokazują różnicę, a p jest co najmniej 0,05, program dopisuje ostrzeżenie, że wynik zależy od metody.

## Ograniczenia
- Jeden mały model, jedna gra, jeden rodzaj błędu. Przyczynę zapisał program znający zasady; agent sam często podaje złą.
- Reguła i prawdziwa przyczyna powtarzają zdanie, które stoi w zasadach gry. Zysk może być przypomnieniem.
- Zdania różnią się nie tylko prawdziwością. „Reguła” nie mówi o poprzedniej grze. „Fałszywa” zawiera dwie rzeczy: że brakowało składników i że ilości były dobre; „prawdziwa” podaje przy okazji regułę. Różnica prawdziwa − fałszywa dotyczy więc całych zdań.
- W 65 z 76 notatek oba polecenia mają inne proporcje, więc uważny model może zauważyć, że „ilości były dobre” nie może być prawdą. Brak szkody po fałszywej nie znaczy, że fałszywe przyczyny są bezpieczne.
- W 7 notatkach (6, 7, 13, 17, 39, 60, 68) na tyle sztuk, ile agent chciał w złym poleceniu, składników i tak by nie starczyło, a w notatce 64 późniejsze dobre polecenie wymagało więcej, niż było w chwili błędu. Gra odrzuciła wszystkie te polecenia z powodu ilości, a na jedną porcję z przepisu starczało zawsze. Wynik podamy też bez tych 8 zadań, jako opis.
- Mniej złych ilości może znaczyć mniej poleceń craft. Dlatego obok liczby na grę podajemy, z ilu poleceń z dobrymi składnikami, i ile gier nie miało żadnego takiego polecenia. Samego spadku nie nazywamy lepszym rozumieniem.
- Zadania wybrano po dawnych porażkach, dlatego wersję „brak” gramy od nowa.
- Po wyniku czytamy ręcznie co najmniej 15 gier (po 3 z każdej wersji), wylosowanych stałym ziarnem.

## Zatrzymanie
Pusty plik `STOP` w tym folderze zatrzymuje grę przed następnym ruchem. Po usunięciu pliku badanie rusza dalej samo przy najbliższym sprawdzeniu (co 10 minut). Po trzech startach z rzędu bez żadnej nowej gry automat staje i czeka na człowieka.
