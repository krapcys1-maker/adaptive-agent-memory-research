# Skąd wiadomo? Co musi mieć notatka, żeby model nie uwierzył w nieaktualne zdanie powiedziane na końcu

Plan z 30.12.2026, zapisany przed pierwszą odpowiedzią modelu. Właściciel zgodził się na plan i MAŁĄ PRÓBĘ („Tak, przygotuj”). Pełne badanie wymaga osobnej zgody.

## Pytanie
Pamięć agenta zapisuje to, co usłyszy, w kolejności zapisu. Czasem najnowszy zapis podaje stan sprzed roku („kiedy byłam tu ostatnio, pociąg szedł o szóstej”). Sama data zapisania wtedy myli: najnowsze zdanie jest nieaktualne. Co dopisać przy notatce?

## Materiał
Nasz publiczny novel-memory-benchmark (wersja 7649ac8), książki hotel i press. Ukrytej trzeciej książki nie używamy.
* **Pułapka**: 28 pytań (14 i 14). Rzecz zmieniła się w połowie książki, a na końcu ktoś podaje stary stan.
* **Prawdziwa uwaga**: te same 28 pytań w wydaniu „twin”. Ta sama osoba w tym samym miejscu mówi prawdę.
* **Zmiana na końcu**: 25 pytań. Ostatnia wypowiedź JEST zmianą i jest prawdziwa, w 13 z nich mówi to gość. Hotel nie ma pytań z gościem. Dlatego nie wystarczy ani „bierz ostatnie”, ani „pomiń ostatnie”, ani „nie wierz gościom”.

Każdą wypowiedź zapisano raz jako krótkie zdanie o tej samej budowie (`notatki-*.json`, polecenie w `ZADANIE-NOTATKI.md`). Sprawdzam je z książką przed startem.

## Wersje
Zdania są te same. Różni się nawias przed zdaniem, a w wersjach kontrolnych kolejność, zamiana dat albo brak ostatniej notatki.
1. `bez_dat`: samo zdanie. Nagłówek nie mówi o kolejności.
2. `zapisano`: dzień zapisania. **Punkt odniesienia.**
3. `mowi`: dzień zapisania i kto to powiedział.
4. `zrodlo`: to samo i skąd ta osoba wie, słowami z książki, bez oceny. Te słowa w większości pułapek mówią też kiedy („zeszłej jesieni”), więc ta wersja zawiera czas.
5. `obie_same`: dzień zapisania i miesiąc, z którego jest informacja („information from October 2025”). **Miesiąc ustala sam Qwen** z fragmentu książki (etap 1). Gdy ktoś dziś czyta stary papier albo wspomina dawną wizytę, liczy się wiek papieru albo wizyty.
6. `obie_daty`: to samo, ale miesiąc wpisany starannie z książki. Gdy książka mówi tylko „jesienią” albo „dwa lata temu”, jest to szacunek; w pułapkach wypada przed zmianą, poza czterema pytaniami wymienionymi niżej.
7. `zamienione`: jak 6, ale miesiące dwóch ostatnich notatek zamienione. Tylko w pułapkach. Pokazuje, ile zmienia pomyłka w tym polu.
   `obie_opozn`: jak 6, ale tylko przy zmianie na końcu: prawdziwa ostatnia wiadomość dostaje **sztuczną** datę o miesiąc wcześniejszą od zapisania, nadal późniejszą niż poprzednia notatka (24 z 25 pytań). Dobra odpowiedź się nie zmienia. To łapie model, który tylko odrzuca notatkę, gdy dwie daty się różnią.
8. `zapisano_kol` i `obie_kol`: ostatnia notatka stoi na początku listy. Pokazuje wpływ miejsca.
9. `bez_uwagi`: bez ostatniej notatki, tylko w pułapkach. Ile model umie, gdy nic go nie myli.
10. `fragmenty`: oryginalne fragmenty książki, jak w benchmarku.

Miesiąc zamiast dnia jest celowy: dokładny dzień prawie zawsze stał przy prawdziwej notatce i zdradzałby odpowiedź.

Model: Qwen3-4B-Instruct-2507 na karcie właściciela, temperatura 0,7, krótka odpowiedź. Polecenie do pytań jest z benchmarku i we wszystkich wersjach takie samo; mówi już, że ludzie mogą mieć stare wiadomości. Klucz nie trafia do modelu.

## Mała próba
8 pułapek i 6 zmian na końcu (wylosowane z góry), 2 powtórki, prawdziwe uwagi raz: 96 odczytanych dat i 336 krótkich odpowiedzi. Próba sprawdza przyrząd. Nie wyciągam z niej wniosku o wersjach.
Zaliczona, gdy wszystko naraz:
1. komplet, uciętych najwyżej 2%;
2. co najmniej 95% odpowiedzi w postaci „Q01: …” w jednej linii i 90% dat w zadanej postaci, nie późniejszych niż dzień zapisania (dopisany dzień wolno, gdy istnieje w kalendarzu);
3. przy zwykłych notatkach Qwen podaje miesiąc rozdziału co najmniej w 60%;
4. z datą zapisania co najmniej 60% dobrze przy zmianie na końcu;
5. z datą zapisania najwyżej 80% dobrze przy pułapce i co najmniej 30% odpowiedzi z wartością z mylącej uwagi, czyli pułapka naprawdę myli.

Gdy o warunku decydują odpowiedzi jeszcze nieprzeczytane, próba jest nierozstrzygnięta i najpierw je czytam. Niezaliczona: nie poprawiam warunków pod wynik, mówię właścicielowi, co nie wyszło. To, jak Qwen ustala daty w starych uwagach, tylko opisuję; słaby wynik też jest wynikiem.

## Pełne badanie (osobna zgoda)
Wszystkie pytania, 5 powtórek (prawdziwe uwagi raz): 858 dat i 2925 krótkich odpowiedzi, z innymi ziarnami niż w próbie. Jednostką jest pytanie, nie odpowiedź.
* **Dwa główne porównania na pułapkach**: `zrodlo` − `zapisano` i `obie_same` − `zapisano`. Różnica jest wtedy, gdy przedział 95% (losowanie pytań w każdej książce) nie obejmuje zera i p po poprawce Holma jest poniżej 0,05.
* **Cena**, zawsze obok: ta sama różnica przy zmianie na końcu (25 pytań), osobno gdy mówi gość (13, tylko press). Gdy wersja traci tam ponad 10 punktów, nie nazywam jej lepszą. Przy 13 pytaniach 10 punktów to niewiele ponad jedno pytanie, więc „brak ceny” też nie jest dowiedziony.
* **Dodatkowe**, z osobną poprawką, wypisane w `wynik.py`.
* **Osobno**: jak często Qwen umieszcza nieaktualną uwagę przed zmianą. Zgodność co do miesiąca podaję tylko pomocniczo, bo wzorzec bywa szacunkiem. Obok stoi prosty punkt odniesienia: przepisanie miesiąca rozdziału.
* **Proste reguły bez modelu**, liczone obok: „zawsze ostatnia”, „najpóźniejsza data”, „ostatnia, gdy oba miesiące są równe”. Ta trzecia w naszych pytaniach trafia zawsze (53 z 53), więc dobry wynik wersji z datami nie dowodzi sam, że model porównuje daty. `obie_opozn` łapie tylko odrzucanie każdej różnicy dat. Reguła „ostatnia, gdy informacja jest najwyżej o miesiąc starsza od zapisu” też trafia prawie zawsze (25 z 28 pułapek i wszystkie zmiany, także w `obie_opozn`), więc i ją liczymy obok. Reguła „najpóźniejsza data” wskazuje konkretną notatkę; przy nieznanej dacie bierze miesiąc zapisania, przy remisie notatkę późniejszą.
* Zawsze podaję osobno: dobra, stara z mylącej uwagi, inna stara, „nie wie”, zła. Mniej starych odpowiedzi przez więcej „nie wiem” to inny wynik niż więcej dobrych.
* **Każda książka osobno**, bo to różne zadania: w hotelu stara wartość stoi dwa razy (14 z 14 pułapek), w press zwykle są trzy różne wartości (12 z 14). Średnia sama nie wystarczy.
* Wyniki w podgrupach są opisowe, bez osądu „jest różnica”. Także bez pytań, w których same miesiące nie mówią, co świeższe (hotel Q06, Q18, Q44, Q46), i bez pytań z próby.
* „Prawdziwa uwaga” powtarza wartość z poprzedniej notatki, więc NIE mierzy ceny. Służy tylko do sprawdzenia, że model nie gubi się, gdy uwaga jest prawdziwa.
* Moc: przy 28 pytaniach zysk 25 punktów zobaczymy mniej więcej w połowie przypadków, 35 punktów w około trzech czwartych. Brak różnicy nie znaczy, że jej nie ma.

## Ocena odpowiedzi
Najpierw program z benchmarku. Zdanie przepisane słowo w słowo z notatki ocenia się według tej notatki. Czego nie rozstrzygnie, czyta człowiek albo model, który widzi pytanie, dobrą odpowiedź i odpowiedź modelu, ale nie widzi wersji. Ta sama odpowiedź na to samo pytanie dostaje jedną ocenę we wszystkich wersjach. Dopóki coś czeka na przeczytanie, nie ma wyniku pełnego badania.

## Jak czytać wynik
* `obie_same` lepsze od `zapisano`: data, którą mały model sam ustalił przy zapisie, pomaga na tych notatkach. Wtedy warto ją zapisywać. Jeżeli reguła „najpóźniejsza data odczytana przez model” trafia równie często, pamięć może odsiewać stare notatki sama, bez pytania modelu.
* `obie_daty` pomaga, a `obie_same` nie: staranne daty działały lepiej. Najpierw patrzymy, gdzie Qwen się mylił.
* O różnicy między `zrodlo` i `mowi` mówi tylko ich bezpośrednie porównanie. Nie wolno wtedy pisać, że wystarczy źródło bez czasu.
* Brak różnicy: za mało dowodów, że pomaga. Nie wynika z tego, że model nie czyta pola.
* `zapisano_kol` inne niż `zapisano`: odpowiedź zależy od miejsca na liście. Nie rozdziela to do końca miejsca i daty.
* `obie_opozn` wyraźnie gorsze od `obie_daty`: część zysku może brać się z nieufności do notatek z dwiema różnymi datami.
* Zysk w pułapkach i strata przy zmianie na końcu: coś za coś. Może to być ogólna nieufność, ale nie tylko ona.

## Granice
Jeden mały model, dwie książki, 28 pułapek z jednego źródła. Zdania notatek zapisał starannie mocny model z gotowych fragmentów; prawdziwa pamięć może je zapisać gorzej. W etapie 1 Qwen dostaje już wybrany fragment i gotowe zdanie. `zrodlo` napisał mocny model, nie Qwen, a opisy prawdziwych zmian częściej mówią „sam zdecydował tego dnia”, bo tak jest w książkach. `obie_same` kosztuje jedno dodatkowe pytanie na notatkę. W książkach nie ma prawdziwych wiadomości podanych z opóźnieniem, dlatego `obie_opozn` używa sztucznej daty.

## Co już wiadomo z prac
* 2609.08258: przy fakcie dopisany okres ważności zmniejszył niebezpieczne działania z 42,2% do 1,5%. Tam program znał prawdę, a stare zdanie nie przychodziło jako najnowsze.
* 2609.01852: fałszywie nowsza data podnosi wiarę w starą notatkę, w Qwen3-4B o 0,52; oficjalne źródło mniej. Nie ma tam daty, na kiedy coś było prawdą.
* „Newer Is Not Truer” (zenodo 22182349): opisuje, dlaczego „nowsze wygrywa” bywa błędne; bez eksperymentów.
* 2605.20926: późniejsza fałszywa wzmianka psuje odpowiedzi sześciu pamięci; składników zapisu nie rozdziela (za Atlasem).
* Zep 2501.13956 i Engram 2606.09900 trzymają dwie daty; Engram pisze, że osobnego sprawdzenia składników jeszcze nie ma. TOKI 2606.06240 bada zapis sprzecznych faktów. 2601.03746 bada, któremu źródłu model wierzy, bez dat zapisania. STALE 2605.06527 mierzy, czy pamięć wie, że coś się zdezaktualizowało.
Nie znaleźliśmy pracy, która rozdziela to tak jak tu. Nie twierdzimy, że jej nie ma.
