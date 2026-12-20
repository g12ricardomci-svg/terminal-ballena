# E0 · Prueba de humo del port de "Mapa Jefa v7.0" (modo Confluencia, valores por defecto) — Aronson, 19-dic-2026

Solo se mira la mecánica y se cuentan señales. **No hay ninguna estadística de resultado** (ni R medio, ni % de aciertos).

- **Tramo:** EURUSD 1H, de 2011-01-01 a 2013-12-31 (dentro de DECIDIR). Las 1.000 primeras velas son calentamiento: la primera señal posible es la vela que cierra el 2011-03-07 a las 02:00 UTC.
- **Código:** `investigacion/confluencia_v7/codigo/` (`v7.py` = port A fiel, `v7_b.py` = port B independiente, `ejecutar.py` = ejecución en 1m, `e0.py` = esta prueba).
- **Salida completa:** `investigacion/confluencia_v7/e0_salida.txt`.

## 1 · Resultado de las comprobaciones

| Comprobación | Resultado |
|---|---|
| Nº de señales (port A) | **250** (130 compras, 120 ventas; 54 con 3 puntos, 181 con 4, 15 con 5) |
| Velas con gatillo (retesteo de FVG, sin puntos ni filtros) | 1.180 alcistas, 1.016 bajistas |
| Cruce A/B vela a vela: gatillo ▲, gatillo ▼, puntos ▲, puntos ▼ | **0 velas distintas** en las 4 series (17.331 velas) |
| Cruce A/B: lista de señales (vela, lado, puntos, SL, TP1, TP2, TP3) | **idéntica**, 250 = 250 |
| Cruce A/B extra (mismo código, otros mercados) | GBPJPY 15m (959 = 959) y BTCUSDT 4H 2017-18 (22 = 22): idénticas |
| Prueba de truncado (10 cortes al azar, semilla 20261219): recalcular con los datos cortados en el cierre de una vela | **10/10** iguales (no mira al futuro) |
| Temporalidad mayor (cierre de la 4H anterior) contra el 1m crudo | 4/4 coinciden (tabla de abajo) |
| Velas OHLC del port contra el 1m crudo (pandas) | 4/4 coinciden |
| Ejecución (primer toque de SL y de cada TP) contra una búsqueda independiente en pandas | 4/4 coinciden al minuto |
| Estados de ejecución de las 250 | 248 se operan (4 con la entrada retrasada a las 23:00 por rollover), 2 "sin precio" (señal el viernes a las 22:00, sin precio en 60 min) |

**Un fallo encontrado y corregido (solo en el port B):** en la primera pasada los puntos de B salían distintos en casi todas las velas. Era un error de B: sumaba booleanos de numpy (`True + True = True`, no 2). Se corrigió en B (se pasa cada condición a entero) y A no se tocó. Después del arreglo, todo coincide. **E0: PASA.**

## 2 · Comprobación a mano de las 2 primeras y las 2 últimas señales

Notación: ATR = ATR14 del gráfico en la vela de la señal. "Vela-2 / vela-1 / vela 0" = las tres velas del FVG. Precios bid de HistData.
Spread de EURUSD 1,2 pips (0,00012); deslizamiento 0,2 pips (0,00002) por lado y el doble en el SL.

### Señal 1 · BUY 4/5 · vela 2011-03-07 15:00 → 16:00 UTC
- **Vela** (desde 1m crudo = port): O 1,4002 · H 1,4013 · L 1,3997 · C 1,4013. ATR = 0,0020953.
- **FVG tocado** (alcista, nacido en la vela de las 10:00): vela-2 H = 1,3987 < vela 0 L = 1,4013 → hueco ✔. Vela-1 alcista, O 1,3987 → C 1,4026: cuerpo 0,0039 = 1,85 ATR > 0,8 ✔. Zona: arriba 1,4013, abajo 1,3987.
- **Gatillo:** L 1,3997 ≤ 1,4013 ✔ · C 1,4013 > 1,3987 ✔ · C 1,4013 > O 1,4002 ✔ · sin rellenar (L 1,3997 > 1,3987) ✔.
- **Puntos:** intención = 5 FVG ▲ contra 1 ▼ → ▲ ✔ · C 1,4013 > EMA144 1,38744 ✔ · rápida 1,39946 > lenta 1,38378 ✔ · último barrido a favor hace 209 velas (> 20) ✖ · 4H anterior (10:00-14:00): cierre 1,4003 (1m de las 13:59 = 1,4003) > EMA50 1,38369 ✔ → **4/5** ✔.
- **Riesgo:** 1,4013 − (mín(1,3987; 1,3997) − 0,1 × 0,0020953) = 0,0026 + 0,00020953 = **0,00280953** (mayor que 0,5 ATR = 0,00104765). SL = 1,4013 − 0,00280953 = **1,39849047**.
- **TP:** no hay ninguna BSL viva por encima → los tres se rellenan con R: TP1 = 1,40410953 · TP2 = 1,40691906 · TP3 = 1,40972859 (3,0 R ≥ 2 ✔).
- **Ejecución:** entra a las 16:00, bid de apertura 1,4012 → paga 1,4012 + 0,00012 + 0,00002 = **1,40134**. Primer minuto con bid ≤ SL: **16:33** (O 1,3985, sin hueco; L 1,3982). Los tres tercios salen en 1,39849047 − 0,00004 = **1,39845047** (los TP se tocan días después, el 17 y 18 de marzo: el SL llega antes). Coincide con pandas.

### Señal 2 · BUY 4/5 · vela 2011-03-08 13:00 → 14:00 UTC
- **Vela:** O 1,3896 · H 1,3913 · L 1,3886 · C 1,3899. ATR = 0,0023769.
- **Ocupación:** la operación de la señal 1 la cerró el propio indicador por SL en la vela de las 16:00 del día 7 → libre ✔.
- **FVG tocado** (alcista, nacido el 2011-03-03 14:00): vela-2 H 1,3868 < vela 0 L 1,3926 ✔; vela-1 O 1,3851 → C 1,3966 (4,0 ATR) ✔. Zona 1,3926 / 1,3868. El FVG alcista de 1,3823 queda por debajo del mínimo: no se toca.
- **Gatillo:** L 1,3886 ≤ 1,3926 ✔ · C 1,3899 > 1,3868 ✔ · C > O (1,3899 > 1,3896) ✔.
- **Puntos:** FVG vivos 3 ▲ / 3 ▼ → empate → manda el último FVG (bajista, nacido a las 08:00) → intención ▼ ✖ · C 1,3899 > EMA144 1,38877 ✔ · rápida 1,39564 > lenta 1,38533 ✔ · barrido a favor hace 6 velas (07:00) ✔ · 4H anterior (06:00-10:00): cierre 1,3927 (1m 09:59 = 1,3927) > EMA50 1,38500 ✔ → **4/5** ✔.
- **Riesgo:** 1,3899 − 1,3868 + 0,1 × 0,0023769 = **0,00333769**. SL = **1,38656231**.
- **TP:** una sola BSL viva arriba, 1,4035 (pivote del 2011-03-07 11:00, confirmado a las 07:00 del día 8), a (1,4035 − 1,3899) / 0,00333769 = 4,07 R ≥ 0,8 ✔ → TP1 = 1,4035 (LIQ) · TP2 = 1,4035 + 1R = 1,40683769 · TP3 = 1,41017538 (6,07 R ≥ 2 ✔).
- **Ejecución:** entra 14:00, bid 1,3900 → paga **1,39014**. Primer bid ≤ SL a las **14:36** (O 1,3867, L 1,3863) → los tres tercios salen en **1,38652231**. Coincide con pandas.

### Señal 249 · BUY 4/5 · vela 2013-12-27 17:00 → 18:00 UTC
- **Vela:** O 1,37642 · H 1,37772 · L 1,37568 · C 1,37677. ATR = 0,0022672.
- **FVG tocado** (alcista, nacido a las 07:00): vela-2 H 1,37472 < vela 0 L 1,37572 ✔; vela-1 O 1,37464 → C 1,37627 (1,34 ATR) ✔. Zona 1,37572 / 1,37472. Los otros tres FVG alcistas (techos 1,37321, 1,37228 y 1,37123) quedan por debajo del mínimo.
- **Gatillo:** L 1,37568 ≤ 1,37572 ✔ · C > 1,37472 ✔ · C 1,37677 > O 1,37642 ✔.
- **Puntos:** 4 ▲ / 2 ▼ ✔ · C > EMA144 1,37114 ✔ · rápida 1,37728 > lenta 1,37085 ✔ · barrido hace 127 velas ✖ · 4H anterior (10:00-14:00): cierre 1,38163 (1m 13:59 = 1,38163) > EMA50 1,37068 ✔ → **4/5** ✔.
- **Riesgo:** 1,37677 − 1,37472 + 0,00022672 = **0,00227672**. SL = **1,37449328**.
- **TP:** sin BSL viva por encima (el máximo de 1,3862 de esa mañana aún no está confirmado como pivote: hacen falta 12 velas) → TP1 1,37904672 · TP2 1,38132344 · TP3 1,38360015 (3 R).
- **Ejecución:** entra 18:00, bid 1,37676 → paga **1,37690**. Primer bid ≤ SL a las **19:13** (O 1,37521, L 1,37421) → salen en **1,37445328**. Coincide con pandas.

### Señal 250 · BUY 3/5 · vela 2013-12-27 20:00 → 21:00 UTC (viernes)
- **Vela:** O 1,37332 · H 1,37418 · L 1,37317 · C 1,37396. ATR = 0,0021787.
- **Ocupación:** el indicador cerró la señal 249 por SL en la vela de las 19:00 → libre ✔.
- **FVG tocado** (alcista, nacido a las 04:00): zona 1,37321 / 1,37235. **Gatillo:** L 1,37317 ≤ 1,37321 ✔ · C 1,37396 > 1,37235 ✔ · C > O ✔. En esta misma vela nace un FVG bajista (1,37595 / 1,37418): cuenta para la intención pero no puede ser gatillo (nació en esta vela).
- **Puntos:** 3 ▲ / 3 ▼ → empate → el último FVG es el bajista recién nacido → intención ▼ ✖ · C > EMA144 1,37127 ✔ · rápida 1,37717 > lenta 1,37097 ✔ · barrido hace 130 velas ✖ · 4H anterior (14:00-18:00; la vela está dentro de la 4H de 18:00-22:00): cierre 1,37677 (1m 17:59) > EMA50 1,37092 ✔ → **3/5** = mínimo ✔.
- **Riesgo:** 1,37396 − 1,37235 + 0,00021787 = **0,00182787**. SL **1,37213213**. TP (sin BSL): 1,37578787 · 1,37761574 · 1,37944361.
- **Ejecución:** entra a las 21:00 (fuera de la ventana de rollover 21:55-23:00), bid 1,37398 → paga **1,37412**. TP1 se toca el domingo 22:01 (H 1,37580 ≥ 1,375788), TP2 el lunes 12:35 (H 1,37770), TP3 el lunes 13:40 (H 1,37991); el SL no se toca. Cada tercio sale en su TP − 0,2 pip y paga **2 noches** (cruza las 21:00 del sábado y del domingo; contar días de calendario equivale al swap triple del miércoles en una semana). Coincide con pandas.

**Nota:** en estas 4 señales no se da el caso "SL y TP en el mismo minuto"; la regla (cuenta como SL) está en `ejecutar.py` y se probará en E1 con un recuento.

## 3 · Recuento en todo DECIDIR (solo nº de señales, para preparar E1 y la revisión visual)

Tabla completa por mercado y temporalidad: `investigacion/confluencia_v7/conteo_senales_decidir.csv`.

| Temporalidad | Señales | Se pueden operar | SL dentro del spread (MT5 las rechaza) | Entrada retrasada a 23:00 | Sin precio |
|---|---|---|---|---|---|
| 15m | 62.264 | 61.609 | 561 (sobre todo USDZAR, USDSGD, USDNOK, ETH) | 1.331 | 94 |
| 1H | 16.768 | 16.599 | 18 | 469 | 151 |
| 4H | 4.859 | 4.725 | 2 | 528 (~1 de cada 9) | 132 |

- Única celda con pocas señales: **BTC 4H (20) y ETH 4H (19)**, porque cripto solo tiene 2017-2018 en DECIDIR.
- En 4H, ~1 de cada 9 señales cierra a las 22:00 UTC (rollover) y su entrada se retrasa a las 23:00.
- Más de un tercio de las señales (15m 24.028, 1H 5.902, 4H 1.555) tienen el TP3 "relleno con R" (no había 3 zonas de liquidez a ≥ 0,8 R).
- "Sin precio" = señal al cierre del viernes (no hay precio en los 60 minutos siguientes). Se cuentan y no se operan.

---

# v7.1 · E0 de los 8 filtros de los libros — Aronson, 20-dic-2026

Solo mecánica y recuentos. **No se ha simulado ninguna salida** (no se llama a `ejecutar.simular`) y no se mira ninguna vela posterior a la señal.

- **Referencia:** `tradingview/mapa_institucional_senales.pine` v7.1 (sha256 `e934912b…c3f837`), ya actualizado por la coordinadora; coincide con la especificación de los 8 filtros.
- **Código:** `codigo/v7.py` con `p={"v71": True}` (el código v7.0 sigue intacto: con `v71=False` da las mismas 250 señales que antes, comparado contra una copia previa del archivo); `codigo/v7_b.py` con `correr_b(..., v71=True)` (filtros vectorizados con pandas y escalera de TP en unidades de R, otra lógica); `codigo/e0_v71.py`. Salida: `e0_v71_salida.txt`.
- **Diferencia declarada (filtro 6):** en Python el spread es el de la tabla de Vantage del prerregistro (EURUSD 0,00012…); en el Pine es el input "Spread típico", por defecto 0 = filtro apagado.

## 1 · Resultado

| Comprobación | Resultado |
|---|---|
| Cruce A/B v7.1, EURUSD 1H 2011-2013 | **14 = 14, idénticas** (vela, lado, puntos, SL, TP1, TP2, TP3) |
| Cruce A/B v7.1, GBPJPY 15m 2011-2013 | **26 = 26, idénticas** |
| Cruce A/B v7.1, BTCUSDT 4H DECIDIR | **1 = 1, idénticas** |
| Cruce A/B v7.0 en los mismos tramos (regresión) | 250 = 250 · 959 = 959 · 20 = 20, idénticas |
| Truncado v7.1 (10 cortes al azar, semilla **20261220**, EURUSD 1H) | **10/10** iguales (no mira al futuro) |

**E0 v7.1: PASA.** No hubo que corregir nada.

## 2 · Comprobación a mano de la primera y la última señal v7.1 (EURUSD 1H 2011-2013)

ATR = ATR14 de la vela de la señal. Velas OHLC y rango de 50 velas recalculados desde la 1m cruda con pandas: coinciden con el port.

### Primera · BUY 5/5 · vela 2011-05-03 09:00 → 10:00 UTC (martes)
Vela: O 1,4784 · H 1,4811 · L 1,4754 · C 1,4805. ATR = 0,00320626. Zona FVG tocada: suelo 1,4743.
Riesgo = 1,4805 − (mín(1,4743; 1,4754) − 0,1 × 0,00320626) = 0,0062 + 0,00032063 = **0,00652063** (2,03 ATR). SL = 1,47397937.
1. **Barrido:** SSL 1,4762 (pivote confirmado el 02-may 17:00, sin tocar hasta entonces: mínimo posterior 1,4770). En esta misma vela L 1,4754 ≤ 1,4762 y C 1,4805 > 1,4762 → barrido alcista hace **0 velas** (≤ 20) ✔.
2. **TP:** única BSL viva arriba 1,4901 → (1,4901 − 1,4805) / 0,00652063 = **1,47 R** (entre 0,8 y 5) ✔ → TP1 = 1,4901 (LIQ). TP2 = mín(1,4901 + 0,00652063; 1,4805 + 5 × 0,00652063 = 1,51310313) = **1,49662063** (2,47 R, R). TP3 = mín(1,50314125; 1,51310313) = **1,50314125** (3,47 R ≥ 2) ✔.
3. **Vela:** rango 0,0057; L + ⅔ × rango = 1,4754 + 0,0038 = 1,4792; C 1,4805 ≥ 1,4792 ✔ (cierra al 89 % del rango).
4. **Descuento:** 50 velas (29-abr 03:00 … 03-may 09:00): máx H 1,4901, mín L 1,4754 → mitad **1,48275**; C 1,4805 ≤ 1,48275 ✔.
5. **Dos velas en contra:** [1] 08:00 O 1,4814 → C 1,4783, bajista, cuerpo 0,0031 = 0,97 ATR (≥ 0,8); [2] 07:00 O 1,4832 → C 1,4813, bajista, cuerpo 0,0019 = 0,59 ATR (< 0,8) → no son las dos fuertes → no bloquea ✔ (por poco).
6. **Riesgo ≥ 8 spreads:** 0,00652063 ≥ 8 × 0,00012 = 0,00096 ✔ (54 spreads).
7. **Viernes ≥ 16 UTC:** cierra martes 10:00 → no ✔.
8. **Killzone:** cierre 10:00 = 600 min, dentro de (420, 600] ✔ (justo en el borde).

### Última · SELL 4/5 · vela 2013-12-24 08:00 → 09:00 UTC (martes)
Vela: O 1,36874 · H 1,36876 · L 1,36717 · C 1,36736. ATR = 0,00102045. Zona FVG tocada: techo 1,36931. Puntos: intención ✖ (resto ✔).
Riesgo = (máx(1,36931; 1,36876) + 0,1 × 0,00102045) − 1,36736 = 0,00195 + 0,00010204 = **0,00205204** (2,01 ATR). SL = 1,36941204.
1. **Barrido:** BSL 1,37085 (pivote confirmado el 23-dic 04:00). Vela del 23-dic 15:00: H 1,37162 ≥ 1,37085 y C 1,37046 < 1,37085 → barrido bajista hace **17 velas** (≤ 20) ✔.
2. **TP:** SSL vivas abajo: 1,36245 (2,39 R), 1,36191 (2,66 R), 1,35423 (6,40 R, > 5 R: fuera), y más lejos. TP1 = **1,36245** (LIQ), TP2 = **1,36191** (LIQ), TP3 = máx(1,36191 − 0,00205204; 1,36736 − 5 × 0,00205204) = máx(1,35985796; 1,35709978) = **1,35985796** (3,66 R ≥ 2, R) ✔. (En v7.0 el TP3 habría sido la SSL de 1,35423 a 6,40 R.)
3. **Vela:** rango 0,00159; H − ⅔ × rango = 1,36876 − 0,00106 = 1,36770; C 1,36736 ≤ 1,36770 ✔ (cierra al 12 % del rango).
4. **Premium:** 50 velas (20-dic 07:00 … 24-dic 08:00): máx H 1,37162, mín L 1,36245 → mitad **1,367035**; C 1,36736 ≥ 1,367035 ✔.
5. **Dos velas en contra:** [1] 07:00 alcista 0,0003 = 0,29 ATR; [2] 06:00 alcista 0,0005 = 0,49 ATR → alcistas pero no fuertes ✔.
6. **Riesgo:** 0,00205204 ≥ 0,00096 ✔ (17 spreads).
7. **Viernes:** martes ✔.
8. **Killzone:** cierre 09:00 = 540 min ∈ (420, 600] ✔.

## 3 · Recuento v7.1 en DECIDIR (solo nº de señales)

Tabla por mercado: `conteo_senales_decidir_v71.csv` (código `codigo/conteo_decidir_v71.py`). Estado de la entrada (sin salida): 2.589 operables, 1 "SL dentro del spread" (GBPAUD 15m), 0 "sin precio", 0 retrasadas por rollover (los filtros 7 y 8 las quitan).

| Temporalidad | v7.0 | **v7.1** | Compras / ventas | Mercados con ≥ 30 |
|---|---|---|---|---|
| 15m | 62.264 | **1.756** | 879 / 877 | 19 de 26 |
| 1H | 16.768 | **550** | 267 / 283 | 5 de 26 |
| 4H | 4.859 | **284** | 147 / 137 | 0 de 26 |

Foco propuesto (1H, 7 mayores + 12 cruces): **479** señales en 9 años (486 si se suma USDSGD).

### Embudo de filtros (orden 1 → 8)
**Estático** = de las señales v7.0, cuántas siguen tras los filtros 1..k, evaluados en su propia vela. **Acumulado** = la regla re-ejecutada con los filtros 1..k (al quitar señales se libera "una a la vez" y salen señales nuevas; k = 8 es v7.1).

| Tras filtro | 15m estático | 15m acum. | 1H estático | 1H acum. | 4H estático | 4H acum. |
|---|---|---|---|---|---|---|
| v7.0 | 62.264 | 62.264 | 16.768 | 16.768 | 4.859 | 4.859 |
| 1 barrido | 12.924 | 20.329 | 2.168 | 3.587 | 810 | 1.219 |
| 2 TP liquidez (0,8-5 R) | 10.155 | 18.598 | 1.728 | 3.230 | 658 | 1.121 |
| 3 vela tercio extremo | 7.502 | 16.064 | 1.257 | 2.760 | 447 | 928 |
| 4 premium/descuento | 3.593 | 9.743 | 588 | 1.619 | 215 | 555 |
| 5 dos velas en contra | 3.355 | 9.459 | 542 | 1.565 | 208 | 546 |
| 6 riesgo ≥ 8 spreads | 1.217 | 3.934 | 421 | 1.284 | 202 | 535 |
| 7 viernes ≥ 16 UTC | 1.152 | 3.800 | 388 | 1.226 | 182 | 511 |
| 8 killzones | 437 | **1.756** | 130 | **550** | 70 | **284** |

Cada filtro por separado (de las v7.0, cuántas pasan solo ese): 15m / 1H / 4H — barrido 12.924 / 2.168 / 810 · TP 45.608 / 12.304 / 3.644 · vela 43.336 / 11.250 / 3.211 · premium/descuento 13.805 / 3.038 / 1.012 · dos en contra 60.875 / 16.376 / 4.782 · riesgo 18.905 / 11.338 / 4.469 · viernes 59.221 / 15.549 / 4.543 · killzone 19.613 / 4.619 / 1.627.
Los que más recortan: barrido (solo ~1 de cada 5-8 señales v7.0 tenía barrido), premium/descuento y killzones; el de riesgo ≥ 8 spreads pesa mucho en 15m.
