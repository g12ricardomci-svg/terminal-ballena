# Prerregistro · ¿Gana la entrada "inicio de tendencia" con otra salida? (17-dic-2026)

**Petición de la dueña:** "busca donde da ventaja con otros tipos de condiciones y hablo de tp".

**Aviso honesto:** con TP 3R ya vimos estos datos (partes 1 y 2 del examen). Esto es **exploración**, no un examen limpio.
- Por eso el listón es mucho más duro.
- Lo que apruebe **solo pasa a papel en vivo**; no a dinero.
- El examen de verdad serán los datos nuevos en papel.

## Entrada (sin cambios)
- La regla regla_v1 congelada, en los 9 mercados.
- Mismos datos: Binance 2019 → nov-2024 para BTC, ETH y PAXG, y HistData para EUR, GBP, AUD, NZD, XAU, S&P y Nasdaq.
- Mismos spreads.

## Salidas (lista cerrada, 11)
1. TP 1R
2. TP 1,5R
3. TP 2R
4. TP 2,5R
5. TP 3R (referencia, ya conocida)
6. TP 4R
7. **TP en el extremo del impulso** (volver a tocar el máximo o mínimo del impulso).
8. **TP por medida del rango:** ruptura + altura del rango.
9. **Break-even:** a +1R, el SL pasa a la entrada; TP 3R.
10. **Salida por tiempo:** se cierra a las 12 horas (24 velas de 30m), sin TP; el SL se mantiene.
11. **Stop que sigue al precio:** cada +1R ganado, el SL sube 1R; sin TP. Máximo, el tiempo de siempre.

Las 11 salidas se miden con todas las entradas y solo con las que van a favor de la vela de 4H cerrada frente a su EMA20 (dato ya anotado por la regla).
- Total: 22 pruebas.

**Ambigüedad:** si en la misma vela de 5m caben el SL y el objetivo o la subida a break-even, cuenta el SL (lo peor).

## Rival A con la misma salida
- La misma ruptura, una entrada al azar entre el final del impulso + 1 y + 12, y el SL a la misma distancia en ATR.
- La salida es idéntica, medida en R. En las salidas 7 y 8 se usa el mismo múltiplo de R que en la operación real.
- Semilla 20261217, 1.000 sorteos.

## Listón (TODO a la vez, en el total de los 9 mercados)
1. **p ≥ 99,8 frente al Rival A.** Es el 95 corregido por 22–24 pruebas (0,05 / 24 ≈ 0,2 %); corrección de Prado.
2. Media > 0 con spread doble.
3. Media > 0 en ≥ 6 de los 9 mercados.
4. Media > 0 en ≥ 4 de los 6 años.
5. Media > 0 sin las 5 mejores operaciones.
6. n ≥ 300.

**Si nada aprueba:** se dice así y se archiva. No se añaden salidas nuevas después de ver los números.

## Añadido (17-dic-2026, antes de ver ningún resultado de este estudio)
Pedido de la dueña, a raíz del video de Orion One. Se añade una salida:

12. **TP escalonado:**
    - el 50 % se cierra en TP 1R;
    - el 30 % en TP 2R;
    - el 20 % restante sigue con stop móvil (cada +1R, el SL sube 1R).
    - Al llegar a +1R, el SL de lo que queda pasa a la entrada.
    - El resultado es la media ponderada en R.

Con ella hay 24 pruebas. El listón no cambia: p ≥ 99,8 y el resto de condiciones.
