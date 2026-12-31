#!/bin/bash
# O kazdej porze, gdy jest ZGODA (wlasciciel 29.12: karta nie musi byc w dzien wolna): kontrola limitu (raz, tylko gdy plik LIMIT tak mowi), proba (raz), gry od miejsca przerwania, wynik dopiero z kompletu. Pliki NIE albo STOP zatrzymuja w kazdej chwili.
set -o pipefail; cd /d/kordynator/workspace/nastepna-gra-pelne || exit 9
bieg() { MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -lc "bash /mnt/d/kordynator/workspace/nastepna-gra-pelne/calosc.sh $*" 2>&1 | tr -d '\0' | tail -4; return ${PIPESTATUS[0]}; }
stoi() { for x in NIE STOP; do [ -e $x ] && { echo "BADANIE ZATRZYMANE: plik $x $(cat $x)"; exit 4; }; done; return 0; }
ten_sam() { stoi; w=$(python -X utf8 -B zestaw.py | tr -d '\r') || { echo "ZLY ZESTAW: $w"; exit 1; }; [[ $w =~ ^[0-9a-f]{16}$ ]] || { echo "ZLY IDENTYFIKATOR: $w"; exit 1; }; [ -z "$ID" ] && ID=$w; [ "$w" = "$ID" ] || { echo "ZGODA ZMIENIONA W TRAKCIE, NIE RUSZAM DALEJ"; exit 1; }; }
[ -s ZGODA ] || { echo "BRAK ZGODY"; exit 5; }
curl -fsS -m 3 http://127.0.0.1:8001/health > /dev/null 2>&1 && { echo "KARTA ZAJETA"; exit 6; }
r=$(( $(MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- date +%s | tr -d '\0\r') - $(date +%s) )); s=$(MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- date +%z | tr -d '\0\r'); [ ${r#-} -le 20 ] && [ "$s" = "$(date +%z)" ] || { echo "ZEGARY WINDOWS I WSL SIE ROZNIA: $r s, $s"; exit 8; }
ten_sam; [ "$(tr -d "[:space:]" < LIMIT)" = 2048 ] || [ -e limit.json ] || { bieg limit.py; k=$?; stoi; [ $k = 0 ] || { echo "KONTROLA LIMITU NIE POSZLA, kod $k"; exit 2; }; echo "LIMIT: $(cat limit.json)"; sleep 10; }
if [ "$(cat PROBA.ok 2>/dev/null)" != "$ID" ]; then
  ten_sam; bieg gry.py proba.jsonl 9; k=$?; stoi; [ $k = 0 ] || { echo "PROBA NIE POSZLA, kod $k"; exit 2; }
  python -X utf8 -B sprawdz_probe.py || { echo "PROBA ZLA, NIE RUSZAM" | tee NIE; exit 2; }; sleep 10
fi
ten_sam; echo "GRAMY $(date '+%d.%m %T')"; bieg gry.py wyniki.jsonl 1,2,3; k=$?; stoi; [ $k = 0 ] || { echo "PRZERWA, kod $k, zapisanych gier $(cat wyniki.jsonl 2>/dev/null | wc -l)"; exit 3; }
ten_sam; python -X utf8 -B analiza.py > wynik.tmp 2>&1 && mv wynik.tmp "WYNIK-$ID.txt" || { echo "ANALIZA PADLA"; tail -5 wynik.tmp; exit 7; }
echo "KOMPLET $(date) WYNIK-$ID.txt"; cat "WYNIK-$ID.txt"
