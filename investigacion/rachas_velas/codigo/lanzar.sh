#!/bin/bash
# uso: lanzar.sh BLOQUE  -> procesa los 26 mercados, 4 en paralelo
cd /tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/rachas
B=$1
M="EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCHF USDCAD EURGBP EURJPY EURCHF EURAUD EURCAD GBPJPY GBPCHF GBPAUD AUDJPY AUDNZD CADJPY NZDJPY USDMXN USDZAR USDNOK USDSEK USDSGD BTCUSDT ETHUSDT"
for m in $M; do [ -f trabajo/$B/$m.pkl ] && [ "$B" != "EXAMEN" ] && continue; echo $m; done | xargs -P 4 -I{} python3 -I codigo/procesar.py {} $B >> trabajo/log_$B.txt 2>&1
echo FIN >> trabajo/log_$B.txt
