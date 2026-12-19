# Prueba de humo del motor de backtest (Aronson-B) — 2026-12-19

## Regla (fijada antes de correr)
EURUSD, velas 1H cortadas desde 1m HistData bid (EST fijo → UTC +5 h), reloj UTC. Señales con cierre de vela en 2018.
SMA10 cruza SMA30 al cierre → entrada a mercado a la apertura de la vela 1H siguiente, en la dirección del cruce.
SL 20 pips, TP 40 pips, medidos desde la apertura bid de la vela de entrada (lo que se ve en el gráfico). 1R = 20 pips.
Una posición a la vez; un cruce con la posición abierta se ignora; solo se sale por SL/TP; SL y TP en el mismo minuto → SL.

## Costes (los del simulador del estudio, `camino/codigo/comun.py` + `operables.py`)
- Spread EURUSD **1,2 pips** (largo compra en ask; corto cierra comprando en ask).
- Deslizamiento **0,2 pips por lado** → **1,6 pips fijos por operación (0,08 R)**.
- "Noche": **1,2 pips (1 spread) por cada 21:00 UTC cruzada** con la operación abierta (el fin de semana cuenta vie+sáb+dom = 3).
- Huecos: el SL se llena en la apertura del minuto si salta el nivel (peor precio); el TP nunca mejora.
- Los cortos se evalúan en ask: el motor recibe sus niveles como nivel_bid + spread (así SL salta cuando el bid toca SL y la salida es ask + desliz).

## Resultado (sin filtro horario, regla tal cual)
| | |
|---|---|
| Señales (cruces) en 2018 | 220 (22 ignoradas por posición abierta) |
| Operaciones | **198** (99 largos / 99 cortos) |
| Ganadoras / perdedoras | 67 TP / 131 SL — acierto **33,8 %** (el equilibrio bruto con 2:1 es 33,3 %) |
| Bruto | **+40,8 pips = +2,04 R** |
| Coste total | **440,4 pips = 22,02 R** → **2,22 pips = 0,111 R por operación** (1,6 fijo + 123,6 pips de 103 noches) |
| Neto | **−399,6 pips = −19,98 R** (−0,101 R por operación) |
| Huecos de SL | 2 (fines de semana: −35,1 y −24,1 pips brutos) |
| SL y TP en el mismo minuto | 0 casos |
| Duración | mediana 7,3 h, máx 90 h |

Con el filtro horario que el motor trae de serie (no abrir 21:00–23:59 UTC): 179 operaciones, 58 TP / 121 SL (32,4 %),
bruto −119,2 pips (−5,96 R), coste 402,8 pips (20,14 R; 2,25 pips/op), neto −522,0 pips (−26,10 R).

Lectura de sanidad: una regla trivial sin ventaja da bruto ≈ 0 (33,8 % vs 33,3 % de equilibrio) y el neto ≈ −coste. Es lo esperable: el motor no regala ni inventa ventaja.

## Primer trade (verificado a mano)
- Señal: vela 1H 2018-01-03 09:00 (cierre 1,20381). SMA10/SMA30: 08:00 = 1,204975/1,204753 (10 arriba) → 09:00 = 1,204742/1,204841 (10 abajo) ⇒ **CORTO**.
- Entrada 2018-01-03 10:00 UTC, apertura bid 1,20380 → vende a 1,20380 − 0,2 = **1,20378**.
- SL 1,20580 / TP 1,19980 (gráfico bid).
- Salida **2018-01-04 11:38**, **SL**: ese minuto H = 1,20580 ≥ SL; antes (1.538 minutos) máx H 1,20577 < SL y mín L 1,20013 > TP ⇒ correcto. Compra a ask 1,20580 + 1,2 + 0,2 = **1,20594**.
- Bruto −20,0 pips; coste 1,6 + 1 noche (03-ene 21:00) 1,2 = **2,8 pips**; neto **−22,8 pips = −1,14 R**. ✔
```
  2018-01-03 09:59  O 1.20382 H 1.20383 L 1.20379 C 1.20381
> 2018-01-03 10:00  O 1.20380 H 1.20381 L 1.20371 C 1.20371   (entrada)
  2018-01-03 10:01  O 1.20368 H 1.20371 L 1.20360 C 1.20366
  2018-01-04 11:37  O 1.20554 H 1.20577 L 1.20553 C 1.20577
> 2018-01-04 11:38  O 1.20580 H 1.20580 L 1.20558 C 1.20559   (SL 1.20580 tocado)
  2018-01-04 11:39  O 1.20558 H 1.20558 L 1.20546 C 1.20553
```

## Último trade (verificado a mano)
- Señal: vela 1H 2018-12-31 16:00 (cierre 1,14545). SMA10/SMA30: 15:00 = 1,144111/1,144264 → 16:00 = 1,144387/1,144230 ⇒ **LARGO**.
- Entrada 2018-12-31 17:00 UTC, apertura bid 1,14545 → compra a 1,14545 + 1,2 + 0,2 = **1,14559**.
- SL 1,14345 / TP 1,14945.
- Salida **2019-01-02 06:10**, **TP**: ese minuto H = 1,14967 ≥ TP; antes (789 minutos) máx H 1,14866 y mín L 1,14424 > SL ⇒ correcto. Vende a 1,14945 − 0,2 = **1,14943**.
- Bruto +40,0 pips; coste 1,6 + 2 noches (31-dic y 01-ene 21:00) 2,4 = **4,0 pips**; neto **+36,0 pips = +1,80 R**. ✔
```
  2018-12-31 16:59  O 1.14545 H 1.14556 L 1.14545 C 1.14545
> 2018-12-31 17:00  O 1.14545 H 1.14566 L 1.14545 C 1.14551   (entrada)
  2018-12-31 17:01  O 1.14551 H 1.14558 L 1.14539 C 1.14557
  2019-01-02 06:09  O 1.14853 H 1.14866 L 1.14849 C 1.14865
> 2019-01-02 06:10  O 1.14865 H 1.14967 L 1.14864 C 1.14940   (TP 1.14945 tocado)
  2019-01-02 06:11  O 1.14937 H 1.14948 L 1.14913 C 1.14916
```

## (a) motor del estudio vs (b) simulador propio
- (a) `operables.Sim.correr/una` sin tocar su lógica; única adaptación: desactivar (parche en memoria) el filtro "no abrir 21:00–23:59 UTC". También se corrió con el filtro.
- (b) escrito desde cero: velas 1H con pandas `floor('h')`, medias con `rolling`, bucle minuto a minuto en Python puro.
- **Sin filtro: 198 vs 198, 198/198 idénticas** (dirección, minuto de entrada, minuto de salida, motivo, neto; máx diferencia 3e-12 pips).
- **Con filtro: 179 vs 179, 179/179 idénticas.**
- Límite de la prueba: (b) reproduce las mismas convenciones de coste (las leí del motor). La coincidencia valida la implementación; las convenciones se validan a mano con los dos trades de arriba.

## Bugs / observaciones del motor
No se encontró ningún bug que cambie resultados. Observaciones (gravedad):
1. **Baja** — Filtro horario 21:00–23:59 UTC metido dentro del simulador (no en la regla). En esta regla quita 19 operaciones y cambia el bruto de +2,0 R a −6,0 R. Debe declararse como filtro.
2. **Baja** — Coste "noche" = 1 spread por cada 21:00 UTC del calendario, incluido sábado (fin de semana ×3) y festivos. Es una aproximación conservadora del swap, no el swap real. Aquí pesa 123,6 de 440,4 pips de coste (28 %).
3. **Baja** — Cuando la regla deja R = None (O1 del estudio), R = |entrada − SL| incluye spread+desliz en largos y solo desliz en cortos: R de los largos ~1,2 pips mayor. Asimetría pequeña en R-múltiplos (no afecta a esta prueba: R fijo de 20 pips).
4. **Info** — Convención del motor: niveles de cortos se comparan en ask (h ≥ SL − spread). Correcto en ejecución, pero quien llame al motor debe saberlo (aquí se pasó nivel_bid + spread).
5. **Info** — En el minuto de llenado de una orden pendiente el SL se ejecuta al nivel aunque la apertura lo haya saltado (no aplica a órdenes a mercado). Efecto despreciable.

## Archivos
- trades: `humo/trades_a.csv`, `humo/trades_b.csv` (sin filtro), `humo/trades_a_con_filtro.csv`, `humo/trades_b_con_filtro.csv`
- código: `humo/codigo/a_motor.py`, `b_propio.py`, `comparar.py`, `resumen.py`, `verifica.py`
