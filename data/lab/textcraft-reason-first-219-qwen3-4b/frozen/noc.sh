#!/bin/bash
# Bez pytania, gdy jest ZGODA (kladzie ja zgoda.py): proba, jej sprawdzenie, bieg, wynik. Pliki NIE albo STOP zatrzymuja w kazdej chwili.
set -o pipefail; cd /d/kordynator/workspace/najpierw-mysl || exit 9
bieg() { MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -lc "bash /mnt/d/kordynator/workspace/najpierw-mysl/calosc.sh $*" 2>&1 | tr -d '\0' | tail -4; return ${PIPESTATUS[0]}; }
stoi() { for x in NIE STOP; do [ -e $x ] && { echo "BADANIE ZATRZYMANE: plik $x $(cat $x)"; exit 4; }; done; }
ten_sam() { stoi; w=$(python -X utf8 -B zestaw.py) || { echo "ZLY ZESTAW: $w"; exit 1; }; [ -z "$ID" ] && ID=$w; [ "$w" = "$ID" ] || { echo "ZGODA ZMIENIONA W TRAKCIE, NIE RUSZAM DALEJ"; exit 1; }; }
[ -s ZGODA ] || { echo "BRAK ZGODY"; exit 5; }
# kolejnosci badan pilnuje karta.py (kolejka.txt)
wolne=; for i in $(seq 540); do stoi; curl -fsS -m 3 http://127.0.0.1:8001/health > /dev/null 2>&1 || { wolne=1; break; }; sleep 20; done; [ -n "$wolne" ] || { echo "KARTA ZAJETA PRZEZ 3 H"; exit 6; }
# plan z identyfikatorem i sumami tego zestawu musi juz lezec na GitHubie; gry.py sprawdza to jeszcze raz przed liczonym biegiem
publiczny() { python -X utf8 -B zestaw.py publiczny || { echo "TEGO PLANU NIE MA NA GITHUBIE"; exit 5; }; }
ten_sam; publiczny; bieg proba.jsonl 9; k=$?; stoi; [ $k = 0 ] || { echo "PROBA NIE POSZLA, kod $k"; exit 2; }
python -X utf8 -B sprawdz_probe.py proba.jsonl || { echo "PROBA ZLA, NIE RUSZAM"; exit 2; }
sleep 10; ten_sam; echo "PROBA DOBRA, RUSZA GLOWNY BIEG $(date)"; bieg wyniki.jsonl 1,2,3; k=$?; stoi; [ $k = 0 ] || { echo "BIEG NIESKONCZONY, kod $k"; exit 3; }
ten_sam; python -X utf8 -B analiza.py wyniki.jsonl > "WYNIK-$ID.txt" 2>&1 || { echo "ANALIZA PADLA"; tail -5 "WYNIK-$ID.txt"; exit 7; }
echo "KOMPLET $(date) WYNIK-$ID.txt"; cat "WYNIK-$ID.txt"
