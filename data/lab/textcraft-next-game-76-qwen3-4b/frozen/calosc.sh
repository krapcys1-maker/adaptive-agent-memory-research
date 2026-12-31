#!/bin/bash
# W WSL: serwer, gry, serwer zgaszony (takze po przerwaniu).  uzycie: calosc.sh PROGRAM [argumenty], np. gry.py wyniki.jsonl 1,2,3
# kody: 0 komplet, 4 STOP albo NIE, 5 bledy, 6 zajete, 7 serwer nie wstal, 8 inny bieg, 9 brak zgody albo proby, 10 przerwane
H=/mnt/d/kordynator/workspace/nastepna-gra-pelne; cd $H || exit 9; PY=~/test-a-feasibility/.venv/bin/python
exec 9> /tmp/pelne.lock; flock -n 9 || { echo juz chodzi; exit 6; }
curl -fsS -m 3 http://127.0.0.1:8001/health > /dev/null 2>&1 && { echo "port 8001 zajety"; exit 6; }
S=; k=9; zgas() { [ -n "$S" ] || return; C=$(pgrep -P $S); kill $S $C 2>/dev/null; for i in $(seq 15); do kill -0 $S 2>/dev/null || break; sleep 1; done; kill -9 $S $C 2>/dev/null; kill -9 -- -$S 2>/dev/null; S=; }
trap 'zgas; echo "$(date "+%d.%m %T") koniec, kod $k" >> przebieg.log; echo "KONIEC kod $k"' EXIT; trap 'k=10; exit 10' INT TERM HUP
stoi() { [ -e NIE ] || [ -e STOP ]; }; czekaj() { for i in $(seq $1); do stoi && { k=4; exit 4; }; sleep 1; done; }
echo "$(date '+%d.%m %T') start $*" >> przebieg.log; $PY -X utf8 -B zestaw.py || exit 9
bash model.sh | cmp -s - MODEL.txt || { echo "MODEL INNY NIZ W ZGODZIE"; exit 9; }
$PY -X utf8 -B -c "import gry, limit, sprawdz_probe; gry.swiat()" || { echo "BRAK KTOREGOS PLIKU PROGRAMU"; exit 9; }
for proba in 1 2 3; do                                   # kazde podejscie ma swiezy serwer
  czekaj 1; bash serwer.sh >> serwer.log 2>&1 9>&- & S=$!
  dobry=; for j in $(seq 200); do curl -fsS -m 3 http://127.0.0.1:8001/health > /dev/null 2>&1 && { dobry=1; break; }; kill -0 $S 2>/dev/null || break; czekaj 3; done
  if [ -n "$dobry" ] && kill -0 $S 2>/dev/null; then nice -n 19 $PY -X utf8 -B "$@" 9>&-; k=$?; [ $k = 5 ] || break; else k=7; fi
  zgas; czekaj 20
done
exit $k
