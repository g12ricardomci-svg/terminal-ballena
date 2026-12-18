# Prerregistro · Tendencia en diario con stop que sigue al precio (18-dic-2026)

**Petición de la dueña:** "no será que lo ves de un enfoque equivocado" → "Probar en diario".

**Por qué este enfoque:** es lo contrario de todo lo probado hasta ahora.
- Temporalidad grande, no 30m.
- Pocas operaciones, aguantadas semanas.
- Sin TP: las ganancias corren.
- Es la familia con más evidencia publicada ("time-series momentum", seguidores de tendencia).

## Datos
- Velas diarias de Yahoo, desde el primer dato hasta el **30-nov-2024**, para decidir.
  - EUR/USD (EURUSD=X), GBP/USD, AUD/USD y NZD/USD;
  - oro (GC=F);
  - S&P 500 (^GSPC) y Nasdaq 100 (^NDX);
  - BTC (BTC-USD) y ETH (ETH-USD).
- **Examen final, sin tocar:** del 1-dic-2024 al 17-dic-2026. Se mira una sola vez, al final.

## Regla única (sin variantes)
- **Compra:**
  - el cierre está por encima de la media simple de 100 días;
  - el cierre es el más alto de los últimos 50 días.
- **Venta:** el espejo de la compra.
- **Entrada:** apertura del día siguiente, más el spread.
- **Stop inicial:** 3 ATR20, contando desde la entrada.
- **Stop que sigue:** cierre más alto desde la entrada − 3 ATR20 (el espejo en venta). Solo se mueve a favor.
  - Sale cuando el mínimo (o el máximo, en venta) toca el stop.
  - Si el día abre ya pasado el stop, sale a la apertura.
- **Sin TP.** Una posición por mercado. Se puede volver a entrar con una señal nueva tras salir.

## Costes
- **Spread:** forex como en `wp.SP` (EUR 0,00012, GBP 0,00016, AUD 0,00015 y NZD 0,00018). El resto, proporcional al precio, como en el examen anterior.
- **Swap (financiación por noche, se paga siempre):**
  - 5 % anual del nocional en forex, oro e índices;
  - 20 % anual en cripto.
  - Se pasa a R: días × tasa / 365 × precio de entrada / riesgo inicial en precio.
- **"Coste doble":** el doble de spread y el doble de swap.

## Rival
- Por cada operación, un día de entrada al azar del mismo mercado y el mismo año, en la misma dirección.
- La gestión es la misma: stop inicial de 3 ATR20, stop que sigue y swap.
- Semilla 20261217, 1.000 sorteos.

## Listón (TODO a la vez, en el periodo de decidir)
1. p ≥ 99 frente al rival.
2. Media > 0 con coste doble.
3. Media > 0 en ≥ 6 de los 9 mercados.
4. Media > 0 en ≥ 60 % de los años.
5. Media > 0 sin las 5 mejores operaciones.
6. n ≥ 300.
7. **Examen final** (dic-2024 → dic-2026): media > 0.

## Qué pasa con el resultado
- **Si aprueba:** solo pasa a papel en vivo. Se informa del riesgo en $ a 0,01 lote, sobre todo en S&P y ETH.
- **Si suspende:** se archiva, sin variantes de periodos ni de stops.
