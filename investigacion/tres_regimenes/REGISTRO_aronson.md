# REGISTRO · Tres regímenes (Aronson, datos) — ejecución del preregistro 922966b

Todo en UTC. Nada de este trabajo toca el bot. No se hizo commit ni push.

## 2026-12-19 03:3x · Comprobaciones de entrada
- Preregistro `investigacion/preregistro_tres_regimenes.md`: commit 922966b, sha256 **f583cca7aef51f844da7bce0ebfacf5cd1387fcc660b54421dd8edb398cdb785** — coincide.
- Aprobación de la dueña: "Medir las tres", con forex y cripto. **Oro (XAUUSD) e índices (SPX, NSX) FUERA** (solo 2019-2024 en disco; no hay DECIDIR ni examen completos). Lo que salga vale solo para forex (24 pares) y cripto (BTC, ETH).
- Datos: forex 1m `camino/trabajo/m1/*.npz` (HistData bid, EST fijo → UTC +5 h); BTC/ETH 1m Binance spot (último trade).
  - Zips Binance: 224/224 con sha256 = CHECKSUM.
  - sha256 de los 26 npz: `trabajo/sha256_npz.txt`.
  - Lista de archivo por par y año + minutos por año (≤ 2022): `res/datos_por_par_anio.csv`, `res/datos_lista.txt`.
  - Faltas: **AUDJPY 2012** solo 33.047 minutos (≈ 9 % del año). **USDMXN y USDZAR** empiezan el 14-nov-2010 (régimen desde ~finales de 2011). No se rellenó nada.
- E0 previa (prueba de humo del motor de camino, `investigacion/prueba_humo/log_humo.md`): superada, 198/198. Para este estudio escribí un motor propio (`codigo/motor.py`) porque el de camino lleva **un filtro interno "no abrir 21-24 UTC"** que este preregistro no tiene. Aquí no se aplica: rige la regla del preregistro (señal al cierre de las 22:00 → entrada a las 23:00). El coste de noche (1 spread por cada 21:00 UTC cruzada) sí coincide con el preregistro. Con el cierre del viernes a las 20:55 nunca se cruza un fin de semana.

## E0 · Prueba de humo (antes de E1)
- **Truncado del régimen:** 1.000 días al azar (≤ 2022, semilla 20261219). Etiquetas, NR7, dirección y valores (ER, ADX, pct, ATR) recalculados cortando los 1m en D−1 22:00: **1.000/1.000** (`res/truncado.json`).
- **Reconstrucción a mano** (`codigo/e0_mano.py`, Python puro con bucles minuto a minuto, régimen y 4H rehechos sin el motor): 3 operaciones por hipótesis (primera, última y una al azar de DECIDIR). Resultado: **9/9 coinciden al pip** (diferencia 0): dirección, minuto de entrada y de salida, motivo, precios, coste y neto. Detalle con las velas 1m en `res/e0_mano.md`.
- Log por hipótesis (DECIDIR):
  - H-T: 1.555 operaciones. Primera: 06-ene-2010 EURCAD, venta a 1,49005, SL 1,50135, sale el viernes 20:55 a 1,48610, coste 8,5 pips (0,075 R). Última: 31-dic-2018 CADJPY, venta a 80,487, SL 81,135, sale por canal a 80,967, coste 16 pips (0,247 R).
  - H-R: 5.983 operaciones. Primera: 04-ene-2010 GBPCHF, venta a 1,67185, SL 1,68148, TP 1,65862, sale por TP, coste 3,5 pips (0,036 R). Última: 31-dic-2018 USDSEK, compra a 8,87982, SL 8,82191, TP 8,99876, sale por TP, coste 91 pips (0,157 R).
  - H-V: 2.850 operaciones. Primera: 04-ene-2010 USDSEK, compra stop a 7,1654, SL 7,1041, TP 7,2938, sale por SL, coste 32 pips (0,050 R). Última: 26-dic-2018 USDCAD, compra a 1,36072, SL 1,35705, TP 1,36834, sale por tiempo a las 20:55, coste 2,4 pips (0,063 R).
- Neutralidad del motor: la gemela a cara o cruz da en bruto +0,005 R (t 0,27), −0,001 R (t −0,09) y +0,005 R (t 0,78) en DECIDIR. Ninguna llega a |t| > 3.
- **E0: PASA** las tres.

## Régimen (DECIDIR + VALIDAR, días laborables con régimen, 2010-2022; `res/regimen_tabla.txt`)
- TENDENCIA 15,6 %, RANGO 26,7 %, COMPRESIÓN 31,3 %. Solapes: TEN∩COM 4,3 %, RAN∩COM 10,2 %, TEN∩RAN 0 %.
- Ningún régimen está fuera de 3-70 % en el agregado. En 54 de 320 mercado-años algún régimen queda < 3 % o > 70 %, casi siempre COMPRESIÓN, que va por rachas: 62,7 % en 2012 y 5,5 % en 2022. Queda apuntado; los umbrales no se tocan.
- COMPRESIÓN sale en ~31 % de los días y no en 20 %: el percentil se mide contra el último año y la calma dura mucho.

## 03:46 · Corrida DECIDIR (entradas < 2019-01-01; ningún minuto ≥ 2019-01-08 cargado)
- `trabajo/ops_decidir.pkl` (sha256 d6cd2528…). E1/E2: `res/e1e2_decidir.txt`, `res/veredicto_e1e2_decidir.json`.

## 03:49 · sha256 del código ANTES de E3 (`trabajo/sha256_codigo_antes_E3.txt`)
- base.py e3f0feb8…, motor.py 12b6c654…, correr.py 4fc79435…, analisis.py eba3093e…, e1e2.py db6510e0…, e3e4.py 5a91d7de…, truncado.py 746de98b…, e0_mano.py f0bbbbf6…, regimen_tabla.py 36cdfdb1…, preregistro f583cca7….

## 03:50 · Corrida VALIDAR (entradas < 2023-01-01; corte duro 2023-01-01 con assert)
- `trabajo/ops_validar.pkl` (sha256 83d3dab5…). Su tramo DECIDIR repite la corrida anterior: **166.124/166.124 operaciones idénticas** (sin fallo de CÓDIGO por "volver a correrlo da otro número"). Última salida: 30-dic-2022 20:55.

## 03:5x · Corrección de código (E4, libro 10 $) — anotada con motivo
- **Fallo:** en `e3e4.py` v1, el Monte Carlo del libro 10 $ remuestreaba solo las operaciones que la cuenta real llegó a hacer antes de quebrar (2-5). Así el horizonte quedaba en 2-5 operaciones, no en "un año medio".
- **Corrección:** la bolsa del Monte Carlo pasa a ser la secuencia de una operación a la vez que la cuenta *podría* tomar (riesgo con 0,01 ≤ 5 $), sin mirar el saldo. El horizonte es esa cuenta / 4.
- v1 guardada en `trabajo/e3e4_v1_antes_correccion.py`. Solo afecta a E4 en sombra. No cambia señales ni operaciones (motor.py y base.py tienen el mismo sha que antes de E3). No hubo que repetir nada desde DECIDIR, así que según la regla 6 N sigue en 12; si se cuenta de forma conservadora, N = 13. No tiene ninguna consecuencia porque el examen no se abre.
- sha256 final del código: `trabajo/sha256_codigo_final.txt` (e3e4.py ff256329…; además, examen.py, resumen_sombra.py, datos_lista.py y diag_dia_previo.py).

## 03:53 · E5 · Examen
- Ninguna variante pasó E2, así que **el examen NO se abre** (`res/examen_no_abierto.txt`). 2023-2026 queda intacto para otra pregunta.
- Protección: `examen.py` exige que alguna variante haya pasado E1-E4 de forma formal y deja un candado `res/EXAMEN_ABIERTO.lock` que impide una segunda apertura. `correr.py` y `base.cargar` cortan en 2023-01-01 con assert.

## HOJA DE RECUENTO DEL EMBUDO
DECIDIR = 2010-2018 (cripto desde que tiene régimen, ~abr-2018). Medias en R por operación. Neta = con costes Vantage; doble = costes × 2.

| Variante | E0 | E1 trades (n · mercados ≥ 5) | E2 coste (bruta / neta / doble · dentro−fuera) | E3 WF | E4 MC | E5 | Dónde murió | Diagnóstico |
|---|---|---|---|---|---|---|---|---|
| H-T base | ✔ 3/3 | ✔ 1.555 · 26 | ✘ −0,013 / −0,112 / −0,211 · −0,027 | — (0) | — (0) | no se abre | **E2** | MERCADO: sin ventaja ni antes de costes; el régimen no aporta |
| H-T R1 (ER ≥ 0,25) | ✔ | ✔ 2.112 · 26 | ✘ +0,005 / −0,094 / −0,193 · −0,009 | — | — | — | E2 (no promovible) | MERCADO + COSTE (bruta ≈ 0, t 0,13) |
| H-T R2 (ADX ≥ 20) | ✔ | ✔ 1.973 · 26 | ✘ +0,011 / −0,089 / −0,190 · −0,002 | — | — | — | E2 (no promovible) | MERCADO + COSTE (bruta ≈ 0, t 0,29) |
| H-R base | ✔ 3/3 | ✔ 5.983 · 26 | ✘ **−0,059 (t −3,3)** / −0,168 / −0,278 · −0,046 | — (0) | — (0) | no se abre | **E2** | MERCADO: bruta claramente negativa (en rango, el exceso de 2 ATR sigue en vez de volver) |
| H-R R1 (z 1,5) | ✔ | ✔ 8.799 · 26 | ✘ −0,045 / −0,154 / −0,264 · −0,043 | — | — | — | E2 (no promovible) | MERCADO |
| H-R R2 (ER ≤ 0,30, ADX ≤ 25) | ✔ | ✔ 10.741 · 26 | ✘ −0,054 / −0,163 / −0,272 · −0,053 | — | — | — | E2 (no promovible) | MERCADO |
| H-V base | ✔ 3/3 | ✔ 2.850 · 26 | ✘ **+0,052 (t 2,6)** / −0,039 / −0,130 · −0,003 | — (0) | — (0) | no se abre | **E2** | MERCADO + COSTE: algo de bruto, el coste (0,09 R) se lo come; el régimen no aporta |
| H-V R1 (pct ≤ 35) | ✔ | ✔ 3.852 · 26 | ✘ +0,034 / −0,053 / −0,139 · −0,030 | — | — | — | E2 (no promovible) | MERCADO + COSTE |
| H-V R2 (sin NR7) | ✔ | ✔ 16.668 · 26 | ✘ +0,016 / −0,046 / −0,107 · −0,003 | — | — | — | E2 (no promovible) | MERCADO + COSTE |
| Control H-T fuera | ✔ | ✔ 7.304 (con fuerza) | +0,024 / −0,085 / −0,194 | — | — | — | referencia | — |
| Control H-R fuera | ✔ | ✔ 15.860 (con fuerza) | −0,019 / −0,122 / −0,226 | — | — | — | referencia | — |
| Control H-V fuera | ✔ | ✔ 5.145 (con fuerza) | +0,027 / −0,036 / −0,099 | — | — | — | referencia | — |

Recuento por etapa (las 9 variantes que se juzgan): E0 9 → E1 9 → **E2 0** → E3 0 → E4 0 → E5 0 (no se abre).
- Relajaciones: las 6 se midieron, una a una y sin combinarlas, solo en DECIDIR (y en VALIDAR como dato). **Ninguna se puede promover**: las bases no murieron en E1 por falta de operaciones (pasaron E1 con holgura), sino en E2. Las relajaciones tampoco pasan E2.
- Holm/DSR: se cuentan 12 pruebas (3 bases + 6 relajaciones + 3 controles). No hay p de E3 que corregir porque ninguna llegó. DSR (N = 12, o 13 de forma conservadora) no se calcula: no hay examen.

### Señales perdidas por motivo (DECIDIR, bases; `res/e1e2_decidir.csv` tiene todas)
- H-T: 3.940 señales → 2.253 con posición abierta, 97 sin precio en 60 min (sobre todo la vela del viernes 18-22), 20 en fin de semana, 10 en día malo, 2 por pico, 107 entradas retrasadas a las 23:00.
- H-R: 16.873 → 10.204 con posición abierta, 653 sin precio, 12 en día malo, 1 con TP < 0,5 R, 522 retrasadas a las 23:00.
- H-V: 3.001 días candidatos → 52 sin llenarse, 69 en día malo, 16 en fin de semana (cripto).
- Velas 4H incompletas: se quitan de la serie (cifras por mercado en `trabajo/recuento_*.json`).

### E1 · Diagnóstico
Todas pasan con holgura y en los 26 mercados. Operaciones frente a días en régimen (suma de mercados en DECIDIR): TEN 8.536 días → H-T 1.555; RAN 14.710 → H-R 5.983; COM∩NR7 2.958 → H-V 2.850. Proporciones coherentes con las reglas (la posición abierta absorbe señales seguidas). **Sin señal de CÓDIGO ni de DATOS en E1.**

### E2 · Coste medio en R por mercado (DECIDIR; `res/coste_por_mercado_decidir.csv`)
- Media: H-T 0,099 · H-R 0,110 · H-V 0,091. En VALIDAR: 0,126 · 0,127 · 0,106.
- Por encima de 0,3 R solo **ETHUSDT** (H-T 0,37, H-R 0,43): con 2 $ de spread, el SL queda demasiado corto. Los más caros después: USDSGD, EURCHF, USDZAR y BTC (0,16-0,28 R).
- Por grupos (H-V, bruta/neta): mayores +0,033/−0,023 (VALIDAR +0,077/0,000); cruces +0,053/−0,052; exóticos +0,058/−0,047; cripto +0,37/+0,18 con 36 operaciones (VALIDAR +0,20/+0,03 con 69): muy pocas para concluir nada.

## E3 / E4 EN SOMBRA (VALIDAR 2019-2022; dato, NO cuenta, NO promueve; `res/e3e4_validar.json`, `res/validar_sombra.txt`)
- Walk-forward anclado: las 9 variantes quedan **APAGADAS los 4 años** (su media neta anclada fue siempre ≤ 0). Por eso hay 0 operaciones que cuenten.
- Neta por año (sombra, sin interruptor), 2019 / 2020 / 2021 / 2022:
  - H-T base: −0,394 / −0,038 / −0,213 / −0,043 (n 206 / 209 / 181 / 200).
  - H-R base: −0,193 / −0,210 / −0,135 / −0,073.
  - H-V base: −0,054 / −0,052 / −0,057 / −0,206.
- VALIDAR junto (bruta / neta / doble / coste): H-T −0,045 / −0,171 / −0,297 / 0,126 · H-R −0,027 / −0,154 / −0,282 / 0,127 · H-V +0,043 / −0,063 / −0,169 / 0,106.
- Monte Carlo (bootstrap por semanas, bloque medio de 4; horizonte = un año medio de VALIDAR):

  | | H-T base | H-R base | H-V base |
  |---|---|---|---|
  | Horizonte (operaciones) | 199 | 748 | 266 |
  | Caída en R: mediana / peor 5 % | 44 / 74 | 127 / 193 | 27 / 47 |
  | Peor racha (peor 5 %) | 18 | 29 | 16 |
  | Libro 10 $: saldo final mediano / peor 5 % | 3,87 / 1,41 $ | 1,84 / 0,78 $ | 2,44 / 0,98 $ |
  | P(ruina ≤ 5 $) | 90 % | 99,7 % | 90 % |
  | P(quiebra) | 2 % | 16 % | 5 % |
  | Cuenta teórica al 1 %: mediana / P(ruina) | 6,99 $ / 7 % | 3,03 $ / 91 % | 8,32 $ / 0,03 % |

  - Falla en los dos libros → MERCADO.
- Cuenta real de 10 $ que empieza en ene-2019: quiebra en 7 (H-T), 14 (H-R) y 20 (H-V) operaciones. "No cabe": 49, 434 y 519 operaciones. Entre el 92 % y el 99 % de las operaciones que caben son **sobre-riesgo**: con 0,01 lote, el SL de 4H en forex vale de media 3,2-3,6 $ frente al objetivo de 0,50 $ (lección 6).
- Comprobación del Monte Carlo: la caída real de 2019 en H-T (83 R) supera el peor 5 % del Monte Carlo (74 R). El preregistro marca esto como CÓDIGO. Mi lectura: 2019 fue el peor año (−0,39 R por operación frente a −0,17 de media) y el Monte Carlo supone un año "medio". En H-R (163 frente a 193) y H-V (42 frente a 47) queda dentro. Se apunta como aviso, sin efecto: no hay nada en E4 formal.
- Aviso de la gemela en VALIDAR (sombra): H-V R2 da en bruto +0,012 R con **t 3,4** (en DECIDIR, t 1,6). El criterio apunta a CÓDIGO o DATOS. Lo más probable es que sea un artefacto de la gemela en H-V: entra a la apertura del minuto en que el precio tocó el nivel, y el SL de ese mismo minuto se llena justo en el nivel. Las gemelas de H-T y H-R entran a mercado y no tienen esto. No cambia nada, porque H-V ya murió en E2.

## Diagnóstico de DATOS (no es un rescate)
- Huecos de HistData: por ejemplo, el 30-nov-2020 faltan las 05:00-24:00 en varios pares. La vela diaria D−1 queda parcial (≥ 300 min) y H-V usa su rango. Operaciones con D−1 "malo" o con < 1.000 min: 1-5 % según la variante. Quitarlas no cambia ningún signo (H-V base neta −0,039 → −0,042). Ver `res/diag_dia_previo.txt`.
- AUDJPY 2012-2013: entre 14 y 25 operaciones por base. Quitarlas no cambia nada (H-V base −0,0394 → −0,0400).
- Picos 1m: excluyen 0-6 operaciones por variante. EURCHF 05-feb-2010 sube 100 pips en 3 minutos y no lo marca la regla de picos (afecta a una operación del control H-T).
- **Conclusión: los DATOS no son el cuello de botella.**

## Desviaciones e implementación (declaradas)
1. Spreads **no revisados en MT5** (no se puede). Se usan los del preregistro: SIN CONFIRMAR.
2. 0,01 lote: forex = 1.000 unidades; cripto = **0,01 BTC / 0,01 ETH (supuesto, SIN CONFIRMAR)**.
3. Oro e índices FUERA. Las conclusiones valen solo para forex y cripto.
4. Motor propio en lugar de `camino/codigo/operables.py`. Sin el filtro 21-24 UTC del motor de camino. Coste de noche = 1 spread por cada 21:00 UTC cruzada, igual que en el preregistro.
5. IMPL: las velas 4H incompletas (< 192 min) se quitan de la serie (no dan señal ni cuentan para ATR, SMA, canales ni salida por tiempo). La entrada exige precio ≤ 60 min después de la hora objetivo. Sin entradas sábado o domingo UTC ni el viernes ≥ 20:55. En H-V, el día del lunes empieza a las 00:00 (para que no haya entradas en domingo). Si las dos órdenes stop saltan en el mismo minuto, se toma la más cercana a la apertura (2 casos en todo DECIDIR). En el minuto de llenado del stop solo cuenta el SL.
6. Compra stop: salta con el ask. Venta stop: salta con el bid. SL y TP de las ventas: saltan con el ask.
7. Bruto = recorrido bid→bid con las mismas salidas. Coste = spread + deslizamiento de entrada y de salida (doble en stops y SL) + noches. El **coste doble se calcula sobre el mismo recorrido** (coste × 2), sin volver a simular con el spread doble.
8. La salida de H-T por tiempo (30 velas de 4H) **nunca salta**: el cierre del viernes a las 20:55 siempre llega antes (salidas: SL 893, canal 307, viernes 1.151).
9. Salidas a la apertura del minuto de las 22:00 (rollover) con el spread normal. El spread real ahí es más ancho, así que esto es algo optimista.
10. La regla del "día malo" se aplica al día de entrada; no se usa para quitar la D−1 como referencia (efecto medido arriba: nulo).
11. AUDJPY 2012 (9 % de los minutos) no se quitó del todo. Efecto medido: nulo.
12. Libro 10 $: elige entre las operaciones del libro R (una por mercado). P(ruina) = tocar ≤ 5 $ en algún momento del horizonte (se da también la del saldo final). La gemela usa la esperanza 50/50 por operación y 1.000 sorteos con semilla 20261219.
13. Corrección de E4 (arriba). N = 12 (o 13 de forma conservadora).
14. 2023-2026 no se ha tocado.
