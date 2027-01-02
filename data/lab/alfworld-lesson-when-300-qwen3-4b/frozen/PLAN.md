# Pełne badanie „kiedy”: mycie i podgrzewanie

31.12.2026. Właściciel zgodził się na start **1 stycznia 2027 o 4:00** czasu rumuńskiego. Pytania, lista gier, teksty i zasady są z planu z 29.12, wersja 2: [PLAN-29-12.md](PLAN-29-12.md). Ten plik mówi tylko, co z niego zostało i co doszło. Wynik nie wchodzi do obecnego preprintu.

## Pytanie

Dopisujemy do lekcji, kiedy ona obowiązuje („when the task asks for a clean object: …”).
1. Czy to pomaga, gdy lekcja pasuje do zadania?
2. Czy to szkodzi, gdy lekcja nie pasuje?
3. Czy działa lepiej niż zdanie, które tylko używa tych samych słów?

## Zakres po małej próbie

Chłodzenie wypadło według zasady z działu 5: z lekcją i obojętnym dopiskiem model wygrał 48 z 48, więc nie było miejsca na zysk ([TRIAL.txt](TRIAL.txt)). Cudza lekcja o chłodzeniu zostaje w podgrzewaniu, tak jak zapisano w planie.

| Gry | Wersje i liczba rozegrań na grę | Rozegrań |
|---|---|---:|
| 150 z myciem, lekcja o myciu | kontrola 1, sama lekcja 1, obojętny 2, słowa 2, kiedy 2 | 1200 |
| 150 z podgrzewaniem, lekcja o myciu | kontrola 1, obojętny 2, kiedy 2 | 750 |
| te same 150, lekcja o chłodzeniu | kontrola 1, obojętny 2, kiedy 2 | 750 |
| **razem** | | **2700** |

Lista to ten sam plik `zadania.jsonl` (450 gier), a program bierze z niego tylko mycie i podgrzewanie. Gry z małej próby nie wchodzą.

## Trzy porównania

1. Mycie: „kiedy” wobec obojętnego dopisku, 150 gier.
2. Podgrzewanie: „kiedy” wobec obojętnego dopisku, w każdej grze średnia z obu cudzych lekcji, 150 gier.
3. Mycie: „kiedy” wobec słów z zadania, 150 gier.

Miara: wygrane. Przedział 98.33% dla każdego, razem 95%; 10 000 losowań gier i 10 000 losowań kuchni, obowiązuje szerszy. Werdykt i kolejne kroki jak w dziale 4 planu; każdy wniosek z (1) i (3) dotyczy tylko mycia. Reszta liczb to opis bez werdyktu. Program [analiza.py](analiza.py) powstał przed startem.

**Co da się zobaczyć:** w (1) różnicę 10 punktów w ok. 60 przypadkach na 100, 15 punktów w ok. 95. W (2) 8 punktów w 51–64, 10 w 71–88. W (3) 5 punktów w ok. 40, 7 w ok. 79. Dawna różnica w (3) wynosiła 5.6 punktu, więc (3) najpewniej wyjdzie nierozstrzygnięte. „Nierozstrzygnięte” nie znaczy „bez różnicy”.

## Jak to idzie

- Program gry, polecenie i ustawienia modelu są te same co w małej próbie. Zmieniły się: lista, liczba powtórzeń, ziarna losowania i godziny pracy.
- Gra bez przerw, 16 gier naraz, z najniższym pierwszeństwem na komputerze. Po awarii wznawia od ostatniej zapisanej gry. Gry idą w losowej kolejności, mycie wymieszane z podgrzewaniem, a wszystkie wersje jednej gry idą obok siebie (uwaga Atlasu), więc pora dnia ich nie różni.
- Czas: ok. 23 godziny, koniec ok. 3:00 w nocy 2 stycznia. To szacunek z małej liczby gier, może się przesunąć o kilka godzin.
- Uruchamia to zadanie Windows, co 10 minut, bez udziału żadnej sesji Claude. Dogrywa brakujące gry tyle razy, ile trzeba; poddaje się dopiero po 3 próbach z rzędu bez żadnej nowej gry.
- Zatrzymanie: pusty plik `STOP` w tym folderze.
- W trakcie nie patrzymy na wygrane, tylko na to, czy gry się zapisują i ile jest błędów. Wynik liczy się sam dopiero z kompletu 2700.

## Znalezione przed startem

W 12 z 150 gier z podgrzewaniem (kubek do ekspresu) gra ma ten sam kubek zapisany naraz na blacie i w ekspresie. Po zabraniu z blatu nadal liczy się jako „w ekspresie”, więc wygrana przychodzi zaraz po podgrzaniu, bez odkładania. Wykrył to przebieg bez modelu, potwierdzają pliki gier ([dwa-miejsca.txt](dwa-miejsca.txt)). Te gry są łatwiejsze we wszystkich wersjach jednakowo. Wszystkie 12 należy do 60 gier „z taką samą rzeczą u celu”, bez których wynik i tak podajemy. Listy nie zmieniamy, bo zapasu nie ma; dochodzi osobne sprawdzenie bez tych 12.

## Słabe miejsca

Te same co w dziale 7 planu. Najważniejsze: jeden mały model, dwie cudze lekcje i jedna czynność, w której nie pasują, 60 gier z podgrzewaniem z taką samą rzeczą u celu, a mycie i podgrzewanie to różne gry.
