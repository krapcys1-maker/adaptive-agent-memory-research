#!/bin/bash
# O kazdej porze: mala proba, gdy jest ZGODA-PROBA; pelne badanie, gdy jest ZGODA-PELNE i proba zaliczona. Bez zgody nic nie rusza. Pliki NIE albo STOP zatrzymuja.
# WYNIK-PROBA.txt mowi kolejce karty, ze na razie nie ma tu nic do zrobienia; przed pelnym badaniem trzeba go usunac (ODCZYT-PROBY.txt zostaje).
set -o pipefail; cd /d/kordynator/workspace/skad-wiadomo || exit 9
stoi() { for x in NIE STOP; do [ -e $x ] && { echo "ZATRZYMANE: plik $x $(cat $x)"; exit 4; }; done; return 0; }
bieg() { stoi; [ -s "ZGODA-${1^^}" ] || { echo "BRAK ZGODY: $1"; exit 5; }; python -X utf8 -B zestaw.py $1 || { echo "ZLY ZESTAW"; exit 1; }
  curl -fsS -m 3 http://127.0.0.1:8001/health > /dev/null 2>&1 && { echo "KARTA ZAJETA"; exit 6; }
  echo "GRAMY $1 $(date '+%d.%m %T')"; MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -lc "bash /mnt/d/kordynator/workspace/skad-wiadomo/calosc.sh $1" 2>&1 | tr -d '\0' | tail -4; k=${PIPESTATUS[0]}; stoi; [ $k = 0 ] || { echo "PRZERWA $1, kod $k"; exit 3; }
  python -X utf8 -B wynik.py $1 > wynik.tmp 2>&1 && mv wynik.tmp "$2" || { echo "LICZENIE PADLO"; tail -5 wynik.tmp; exit 7; }; echo "KOMPLET $1 $(date '+%d.%m %T')"; cat "$2"; }
[ -s ODCZYT-PROBY.txt ] || bieg proba ODCZYT-PROBY.txt
[ -e ZGODA-PELNE ] || { cp ODCZYT-PROBY.txt WYNIK-PROBA.txt; echo "PROBA ZROBIONA, pelne badanie czeka na zgode"; exit 0; }
grep -q "^PROBA ZALICZONA" ODCZYT-PROBY.txt || { echo "PROBA NIEZALICZONA"; exit 5; }
[ -s WYNIK-PELNE.txt ] || bieg pelne WYNIK-PELNE.txt
