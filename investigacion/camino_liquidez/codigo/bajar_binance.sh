#!/bin/bash
# Descarga velas 1m spot BTCUSDT y ETHUSDT (mensuales) de data.binance.vision + checksum
D=$1
cd "$D" || exit 1
for s in BTCUSDT ETHUSDT; do
 for y in $(seq 2017 2026); do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  ym="$y-$m"; [[ "$ym" < "2017-08" ]] && continue; [[ "$ym" > "2026-11" ]] && continue
  f=$s-1m-$ym.zip; u=https://data.binance.vision/data/spot/monthly/klines/$s/1m/$f
  [ -s "$f" ] || curl -sS --retry 3 -o "$f" "$u"
  [ -s "$f.CHECKSUM" ] || curl -sS --retry 3 -o "$f.CHECKSUM" "$u.CHECKSUM"
 done; done
done
sha256sum -c *.CHECKSUM 2>&1 | grep -v ": OK" ; echo FIN
