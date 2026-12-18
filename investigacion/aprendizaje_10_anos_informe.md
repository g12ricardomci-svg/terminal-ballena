# Aprendizaje 10 años — estudio descriptivo (Aronson-B)

**Período mirado: 2016-01 → 2022-12. Nada de 2023 en adelante.**
- Yahoo se pidió con `period2 = 2023-01-01`. Los zip de HistData de 2023 y 2024 no se abrieron.
- Cada carga recorta las fechas y comprueba con `assert` que la fecha máxima es anterior a 2023-01-01.
- Solo describe: no se ha optimizado ninguna estrategia.

## Datos
- **Yahoo v8 diario:** GC=F (oro), BTC-USD, ETH-USD (desde 2017-11-09), ^GSPC, ^NDX y DX-Y.NYB (solo para la correlación con el oro).
  - Se descargó desde 2015-06, pero se recortó a 2016-01-01 antes de cualquier cálculo.
  - Por eso la EMA200 necesita unas 300 jornadas de calentamiento. Los regímenes empiezan hacia nov-2016, y en ETH hacia sep-2018.
- **Forex:** HistData M1 con hora EST fija (+5 h = UTC), pasado a vela diaria con corte a las 00 UTC.
  - Las barras del domingo (22–24 UTC) se suman al lunes. Se quitan los días con menos de 300 minutos.
  - 2016–2018 se descargó ahora (12 zip, todos correctos; registro en `hd_log.txt`). 2019–2022 viene de `scratchpad/hd/`.
  - HistData no falló en ningún año, así que no hizo falta Yahoo como respaldo.
- **Comprobación:** las velas diarias de HistData y Yahoo difieren en unos 8–10 pips de máximo y mínimo (mediana). Es coherente con fuentes distintas.
- **Avisos:**
  - El cierre de los índices (21 UTC) y el del forex (00 UTC) están desfasados unas 3 h. Eso rebaja un poco las correlaciones entre ellos.
  - La cripto tiene 7 velas por semana; el resto, 5.

## Scripts y archivos
- `bajar_yahoo.py`, `bajar_hd_1618.sh` y `construir_fx.py`: datos (en `raw/`).
- `analisis.py`: todo el estudio. La salida completa está en `salida_analisis.txt`.
- `analisis_barrido_base.py`: base justa para el barrido.
- CSV `t1_*` … `t7_*`, uno por apartado.

---

## 1. Regímenes
**Definición:**
- **Alcista:** C > EMA200, EMA50 > EMA200 y la pendiente de la EMA50 en 20 velas es mayor de 0,5 ATR.
- **Bajista:** el espejo.
- **Lateral:** todo lo demás.
- Los tramos de menos de 5 velas se absorben (`t1_regimenes.csv`).

| Mercado | Alc % | Baj % | Lat % | Dur. tendencia alcista med/p75 | Dur. tendencia bajista med/p75 |
|---|---|---|---|---|---|
| Oro | 35 | 17 | **49** | 41/53 | 34/43 |
| BTC | 40 | 29 | 31 | 52/92 | 48/65 |
| ETH | 34 | 33 | 33 | 54/117 | 41/58 |
| S&P | **62** | 11 | 27 | 79/107 | 36/44 |
| Nasdaq | **63** | 10 | 27 | 79/101 | 41/51 |
| EUR | 23 | **42** | 36 | 83/87 | 51/65 |
| GBP | 25 | 33 | 42 | 36/66 | 35/62 |
| AUD | 21 | 39 | 40 | 46/74 | 38/58 |
| NZD | 20 | 37 | 43 | 31/56 | 54/68 |

- Un tramo de tendencia "limpia" dura una mediana de 1,5–4 meses (31–83 velas), con p75 de 43–117.
- El lado de EMA50 frente a EMA200 se mantiene mucho más: mediana de 54–407 velas.
- La dirección dominante depende del mercado y de la época:
  - Índices, alcistas.
  - Forex, bajista (el USD fuerte de 2018–2022).
  - Oro, casi la mitad del tiempo lateral.

**Primer mes tras el cruce EMA50/200** (78 cruces, `t1_primer_mes_cruces.csv`):
- A favor a las 21 velas: 50 % los alcistas y 52 % los bajistas.
- Mediana de +0,31 y +0,13 ATR.
- Excursión adversa mediana: −1,7 ATR.
- El 88 % de los cruces aguanta 21 velas sin deshacerse. Aun así, el precio no avanza: el cruce llega cuando el movimiento ya está hecho.
- Por año, el porcentaje a favor va del 39 al 67 %, sin patrón.

## 2. Cómo nace un gran giro
**Evento:**
- El cierre se aleja del mínimo de 52 semanas (365 velas en cripto) un +umbral, o del máximo un −umbral.
- El evento se rearma con cada nuevo extremo.
- **Umbral:**
  - 20 % en oro, S&P y Nasdaq.
  - 1 sigma anual en el resto, porque 20 % es ruido en cripto e imposible en forex: BTC 75 %, ETH 98 %, EUR 7,3 %, GBP/AUD/NZD unos 10 %.
- Hay 42 eventos (`t2_giros.csv`).

| | n | Días extremo→confirmación (mediana) | ATR al extremo / ATR 40 velas antes | % que expande vol. | Barrido % | Retest (doble suelo/techo) % |
|---|---|---|---|---|---|---|
| Giro alcista (suelo) | 21 | 40 | 1,6 | 95 | 57 | 43 |
| Giro bajista (techo) | 21 | 110 | 1,2 | 57 | 76 | 24 |
| Base: todos los días en extremo de 52 s | 409 / 1041 | – | 1,2 / 0,9 | 77 / 35 | 40 / 32 | – |

**Lectura:**
- **Los suelos nacen con la volatilidad en expansión** (95 %), pero cualquier nuevo mínimo de 52 semanas ya expande en el 77 % de los casos. Es solo algo más extremo, no una señal propia.
- **Los techos se forman en calma:** el rango de 10 días se contrae (mediana 0,8 frente a los 20 días anteriores). La caída tarda en confirmarse (mediana de 110 velas).
- **Los suelos se confirman rápido** (mediana de 40 velas).
  - Forma de la base: el 43 % hace retest (doble suelo) y el resto es una "V".
  - Con al menos 2 pivotes, los mínimos son estrictamente crecientes en el 53 % de los casos.
  - En los techos, los máximos decrecientes limpios solo aparecen en el 12 %: los techos son desordenados.
- **El barrido NO distingue.** Base justa: extremos de 52 semanas que además son pivote de 10 velas (`t2_pivotes_52s_barrido.csv`).
  - El 70–75 % barre un pivote anterior.
  - Se convierte en gran giro el 18–19 % de los que barren, frente al 17 % (techos) y el 35 % (suelos, n = 26) de los que no barren.
  - Confirma la lección 16: el barrido es lo normal en un extremo y no anuncia el giro.

**Ejemplos:**
1. **S&P / Nasdaq, suelo del 2020-03-23.** ATR multiplicado por 9,5 y por 6,9 frente a 40 velas antes, con barrido. Fue una "V" sin retest: +20 % en 10–12 velas.
2. **BTC y ETH, suelo del 2018-12-15.** Venía de 15 ATR de caída. En el suelo, el rango de 10 días se comprimió a un tercio (0,33 y 0,27), con barrido y una base larga: 111–139 velas hasta confirmar.
3. **GBPUSD, suelo del 2022-09-26** ("mini-budget"). Vela de capitulación de 3,3 ATR, sin barrido, en "V". Confirmó +10 % en 6 velas.
4. **BTC, techo del 2017-12-17.** Barrido del máximo previo y 337 velas hasta −75 %, sin máximos decrecientes limpios.
5. **Oro, suelo del 2018-08-16.** Base lenta de 212 velas, sin barrido. Mecha de rechazo en el 63 % de la vela.

## 3. Retrocesos dentro de tendencia
**Método:**
- Zigzag de 3 ATR (de 2 ATR como sensibilidad).
- El impulso va a favor del régimen y el retroceso es el tramo siguiente.
- El zigzag impone un mínimo igual a su umbral (`t3_*`).

**Resultados** (3 ATR, n = 285):
- Profundidad mediana: **5,2 ATR** (p75 7,0).
- **73 % del impulso** (p75 115 %).
- Duración: **11 días** (p75 22).
- El **33 %** supera el 100 % del impulso, es decir, la tendencia se rompe.
- **Por lado:**
  - En alcista: 5,1 ATR, 70 % del impulso, 8 días.
  - En bajista: 5,4 ATR, 78 % del impulso, 18 días (los rebotes en bajada son más largos).
- **Robusto:** todos los mercados dan una mediana de 4,5–6,0 ATR, y por año de 3,6 a 5,6.
- **Con 2 ATR:** mediana de 3,5 ATR, 84 %, 6 días y 40 % por encima del 100 %.

## 4. Volatilidad
ATR14 % medio por año (`t4_atrp_por_ano.csv`):
- 2017, 2019 y 2021 fueron años tranquilos.
- 2020 y 2022 doblaron el ATR en oro, índices y forex. Por ejemplo, S&P: 0,58 % en 2017 y 2,03 % en 2020.
- La cripto fue máxima en 2017–2018 y 2021.

**Rachas** (`t4_rachas.csv`). Un día "grande" es un día dentro del 5 % de mayor |retorno|.
- La probabilidad de otro día grande en las 5 velas siguientes es del 36–57 %, frente al 16–21 % incondicional.
- Los barajados dan como mucho un 27–30 % (p95). Pasa en los 9 mercados.
- Lo más fuerte es en S&P y Nasdaq (57 %, autocorrelación de |r| de 0,42 y 0,33).

**Mayores días** (`t4_dias_mayores.csv`):
- Se concentran en mar-2020: BTC −46 % el 2020-03-12, ETH −55 % ese mismo día, S&P −12,8 % el 2020-03-16.
- Brexit: GBP −8,5 % el 2016-06-24.
- 2022-11-04 y 2022-11-10 (dato de IPC USA): el forex y el Nasdaq subieron de golpe.

## 5. Calendario
`t5_*`. El p-valor sale de comparar la F de grupos con 2000 barajados.
- **Mes:** ningún mercado baja de p 0,33. Septiembre es el peor mes, o casi, en los 9 mercados (todos negativos), pero ningún test lo aprueba. Además, es en parte el mismo hecho repetido: el USD sube y todo lo que cotiza en USD baja.
- **Día de la semana:** p < 0,05 solo en GBP (0,015), AUD (0,026) y NZD (0,012). En los 4 pares, el **viernes es el peor día** (de −0,03 a −0,11 % de media). Pero son pares muy correlacionados, así que cuenta como un solo hallazgo. Con 18 pruebas se espera ~1 por azar: queda como **sospecha**.
- **Índices, oro y cripto:** ruido (p 0,53–0,96).

## 6. Relación entre mercados
Correlaciones de 60 días (`t6_*`):

| Par | Total | % de ventanas < 0 | 2016 → 2022 por año |
|---|---|---|---|
| Oro ~ DXY | −0,41 | 91 | de −0,31 a −0,55 todos los años |
| BTC ~ Nasdaq | 0,26 | 30 | −0,05, −0,02, 0,10, 0,01, **0,33, 0,29, 0,57** |
| AUD ~ S&P | 0,43 | 2 | de 0,13 a 0,56 |
| Oro ~ S&P | 0,03 | 62 | cambia de signo (−0,27 → +0,10) |
| ETH ~ BTC | 0,79 | 0 | 0,77–0,90 |
| AUD ~ NZD / EUR ~ GBP | 0,84 / 0,60 | 0 | siempre positivas |

- **Risk-on** (S&P, Nasdaq, AUD) **frente a refugio** (oro, USD): de −0,26 a +0,06 por año. Rango de 60 días: de −0,74 a +0,41.
- El refugio no siempre actúa: en 2020–2021 la correlación fue positiva.

## 7. Rango del día y máximo semanal
`t7_*`:
- **El día supera el máximo de ayer** en el 48–56 % de los casos y **rompe el mínimo** en el 41–50 %.
- **Al menos uno de los dos:** 81–90 %.
- **Día interior:** 10–19 %.
- Si ayer cerró en su tercio alto, se supera el máximo en el **71–79 %**; si cerró en el tercio bajo, en el 18–32 %. Es mecánico (lección 19).
- **Máximo semanal en lunes o martes:**
  - Oro 39 %, S&P 32 %, Nasdaq 36 %, forex 40–44 %.
  - Es igual o menor que el barajado del orden de los días de cada semana (35–44 %). No hay efecto.
  - En índices, el viernes hace el máximo semanal el 34–36 % de las veces, por la deriva alcista.
  - **Excepción, la cripto:** el lunes hace el máximo semanal el 27–30 % de las veces. Lunes o martes, en BTC el 37 % y en ETH el 41 %, frente a un barajado de 31–33 % (por encima del p95).

---

## Lo que el mercado enseña
1. **[ROBUSTA]** La volatilidad viene en rachas: tras un día enorme, otro llega en menos de 5 días con el doble de probabilidad (9 de 9 mercados).
2. **[ROBUSTA]** El ATR puede doblarse de un año a otro (2017 → 2020, 2021 → 2022). Un lote fijo de 0,01 significa un riesgo variable.
3. **[ROBUSTA]** El cruce EMA50/200 llega tarde: el primer mes tras él es una moneda al aire (50–52 %, −1,7 ATR en contra por el camino).
4. **[ROBUSTA]** Los retrocesos son profundos: mediana de 5 ATR y unas ¾ partes del impulso. Uno de cada tres rompe la tendencia. Un SL estrecho dentro del retroceso salta.
5. **[ROBUSTA]** Casi siempre se rompe el máximo o el mínimo de ayer (81–90 %), y el lado lo marca dónde cerró ayer. Sirve para leer, no para elegir el lado.
6. **[ROBUSTA]** Las tendencias limpias duran 1,5–4 meses y del 27 al 49 % del tiempo es lateral.
7. **[ROBUSTA]** Oro y dólar van en contra en el 91 % de las ventanas, todos los años.
8. Los suelos nacen con la volatilidad en expansión y se confirman rápido. Los techos se forman en calma y tardan el triple. Hay pocos casos (42).
9. El barrido de un extremo es lo normal (70–75 %) y no anuncia el giro. Coincide con la lección 16.
10. **[NO ROBUSTA, cambia]** Las correlaciones cambian de régimen: BTC–Nasdaq pasó de 0 a 0,57 y oro–S&P cambia de signo.
11. El calendario es casi todo ruido. Solo queda la sospecha de un viernes con el dólar fuerte en forex y de un septiembre débil.
12. "El máximo semanal se hace lunes o martes" no se cumple fuera de la cripto.

## Hipótesis para el período guardado (2023–2026). NO probadas.
**Costes** (los del contrato anterior):
- Spread: EUR 1,2, GBP 1,6, AUD 1,5 y NZD 1,8 pips; S&P 0,6 pt; Nasdaq 1,5 pt. ETH: 0,15 % ida y vuelta (supuesto, falta confirmarlo en Vantage).
- Swap: 5 %/año en forex, oro e índices; 20 %/año en cripto.

**H1 — Rachas de volatilidad**
- **Regla:**
  - Día grande: |ret cierre a cierre| ≥ el p95 de los 252 días previos (sin mirar adelante).
  - Medida: P(otro día grande en las 5 velas siguientes | hoy grande) frente a la incondicional.
- **Coste:** no aplica (es un filtro).
- **Aprueba si:**
  - el cociente es ≥ 2 en 7 o más de los 9 mercados;
  - el ATR medio de los 5 días siguientes es ≥ 1,3 veces el ATR de 20 días previo.
- **Uso:** no abrir operaciones nuevas en las 3 velas que siguen a un día grande.

**H2 — Viernes de dólar fuerte**
- **Regla:**
  - Vender EUR, GBP, AUD y NZD frente al USD a las 00:00 UTC del viernes (0,01 lote) y cerrar el viernes a las 20:55 UTC.
  - Stop de 1,5 ATR14.
- **Coste:** el spread indicado más 0,5 pip de deslizamiento por lado. No hay swap.
- **Aprueba si:**
  - la media neta de la cesta es > 0 con t ≥ 2 sobre los viernes (unos 200);
  - es positiva en 3 o más de los 4 pares;
  - y en 3 o más de los 4 años.

**H3 — Septiembre débil**
- **Regla:** retorno del 31-ago al 30-sep en 9 mercados × 4 años = 36 casos.
- **Coste:** no aplica.
- **Aprueba si:**
  - hay 24 o más casos negativos de 36;
  - hay 6 o más mercados negativos en 3 o más de los 4 años (la correlación hace optimista contar solo los casos).

**H4 — Profundidad de los retrocesos**
- **Regla:** el mismo zigzag de 3 ATR y el mismo régimen.
- **Coste:** no aplica.
- **Aprueba si**, sobre el total de mercados (n ≥ 120):
  - la mediana está entre 4 y 6,5 ATR;
  - el p75 es ≤ 8,5 ATR;
  - y el porcentaje por encima del 100 % del impulso es ≤ 40 %.

**H5 — Entrada a favor tras retroceso** (S&P, Nasdaq y ETH; oro y BTC aparte)
- **Regla:**
  - Régimen alcista (definición del apartado 1). El bajista, en espejo.
  - Retroceso de 3 ATR o más desde el máximo de las últimas 20 velas, sin cierre por debajo de la EMA200.
  - Entrada al cierre del primer día que cierra por encima del máximo del día anterior (giro, lección 9).
  - SL en el mínimo del retroceso − 0,5 ATR. TP en 2R. Salida por tiempo a las 20 velas.
- **Coste:** spread y swap diario.
- **Aprueba si:**
  - hay 30 operaciones o más;
  - la esperanza neta es ≥ +0,10R y el PF neto ≥ 1,2;
  - es positiva en 3 o más de los 4 años;
  - y queda en el p95 o más frente a la misma salida con entrada en un día aleatorio del régimen (1000 barajados).
- **Aviso:** H5 tampoco se ha medido en 2016–2022. Prado decide si antes se mide una sola vez en el aprendizaje, con los parámetros congelados.
