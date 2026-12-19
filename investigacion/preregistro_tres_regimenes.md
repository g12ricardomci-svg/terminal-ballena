# Preregistro: una hipótesis por régimen (tendencia, rango, compresión) y el embudo de validación (Prado, 19-dic-2026)

Escrito ANTES de tocar datos para esta pregunta. No se ha calculado ningún régimen, ninguna señal ni ningún resultado.
Solo se miraron los NOMBRES de los archivos de datos para saber qué años hay (§5).
Este documento no cambia el bot y no se hace commit.

## 0 · Qué pide la dueña y de dónde venimos

**Lo que pide:**
- Separar **generar** de **validar**: nada de miles de estrategias de golpe.
- **Una sola hipótesis por régimen** (tendencia, rango, volatilidad) con entrada, salida y tamaño exactos.
- Contar **cuántas pasan cada etapa** (trades mínimos → coste real → walk-forward → Monte Carlo), para ver si el cuello de botella es de **datos**, de **código** o de **mercado**.

**Memoria (lo que ya se probó y falló; no se repite):**
| Idea ya medida | Resultado | Qué cambia aquí |
|---|---|---|
| Máximo de 50 días + SMA100, diario (REGISTRO 18-dic, "A") | Suspende (swap, forex pierde) | Aquí: ruptura de 20 velas en **4H**, **solo** dentro de una tendencia medida por eficiencia + ADX diario, y con control fuera del régimen |
| TSMOM 12 m y SMA 10 meses | Suspenden; imposible con 10 $ | No se repite el horizonte de meses |
| OrionONE A/C (squeeze Bollinger en 30m) | Suspende (p0, 0/6 años) | Aquí: compresión **diaria** (percentil de ATR) + NR7 y ruptura **intradía** del rango de ayer (Crabel). 30m no se vuelve a tocar (lección 5) |
| OrionONE B (vuelta a la EMA50 con ADX < 20, 30m, z ≥ 3) | Suspende | Aquí: 4H, rango definido con eficiencia **y** ADX diario, TP a la media. Es lo más parecido a algo ya suspendido: se dice abiertamente y se espera que falle |
| Camino de liquidez / imán / X1 / CRT / EMAs / calendario / velas seguidas | Todo archivado o en curso aparte | Nada de liquidez, mapas, EMAs de la dueña, IBS ni rachas de color |

**Por qué se justifica medir algo parecido a lo ya suspendido:**
1. Lo que se pide ahora no es "una estrategia ganadora" sino **un diagnóstico del embudo**: hacen falta reglas clásicas, con literatura detrás y sin perillas, para ver en qué etapa muere cada una y por qué.
2. Ninguna prueba anterior comparó **la misma regla dentro y fuera de su régimen**. Esa comparación es nueva y es la que dice si "el contexto" (lo que la dueña llama "según el contexto") aporta algo.
3. El estudio del camino (Y2) encontró que la **compresión y el ATR diario** predicen algo mejor si el precio barre o rompe (+1,5 %, descriptivo). H-V comprueba si eso se puede **cobrar** en su forma más simple. Aviso: esto es conocimiento que ya vimos en 2010-2018, así que H-V no es del todo "a ciegas" (se declara).

**Lecciones que pesan aquí:** 5 (en marcos cortos el spread manda → se usa 4H y diario, no 30m ni menos) · 6 (la cuenta de 10 $ limita los mercados) · 7 (el swap se come las tendencias lentas → salidas por tiempo cortas) · 11 (todo se escribe antes) · 22 (los retrocesos miden ~5 ATR diarios: un SL corto queda en el ruido) · 29 (algo "demasiado bueno" es probablemente un fallo de datos).

---

## 1 · El RÉGIMEN (solo con pasado, umbrales fijados ahora)

**Vela diaria:** corte a las **22:00 UTC** para todos los mercados (también cripto). La vela del día D va de D−1 22:00 a D 21:59 UTC. Los domingos de forex pasan al lunes. Se quitan los días con menos de 300 minutos.

**El régimen del día D se calcula SOLO con las velas diarias cerradas hasta D−1.** Vale para todas las velas de 4H del día D.

**Indicadores (todos sobre la diaria, a D−1):**
- **Eficiencia de Kaufman, ER20** = |C(D−1) − C(D−21)| / Σ de |C(i) − C(i−1)| para i = D−20 … D−1. Va de 0 (ruido puro) a 1 (línea recta).
- **ADX14** de Wilder (suavizado de Wilder, alpha = 1/14).
- **ATR14** de Wilder; **pctATR** = percentil de ATR14/C dentro de los últimos 250 días (incluido D−1).
- **Dirección de la tendencia** = signo de C(D−1) − C(D−21).
- **NR7:** el rango (H−L) de D−1 es el menor de D−7 … D−1.

**Etiquetas (fijas):**
| Régimen | Condición | Para qué hipótesis |
|---|---|---|
| **TENDENCIA** | ER20 ≥ 0,35 **y** ADX14 ≥ 25 | H-T |
| **RANGO** | ER20 ≤ 0,20 **y** ADX14 ≤ 20 | H-R |
| **COMPRESIÓN** (volatilidad baja) | pctATR ≤ 20 % | H-V |

- TENDENCIA y RANGO no pueden darse a la vez. COMPRESIÓN es una etiqueta aparte y puede coincidir con las otras; se informa la tabla de solapes.
- **Origen de los umbrales:** ADX 25/20 es la convención de Wilder (*New Concepts in Technical Trading Systems*, 1978, libro). ER es de Kaufman (*Trading Systems and Methods*, libro); 0,35/0,20 son cortes redondos elegidos hoy sin mirar datos. pctATR ≤ 20 % = el quintil más tranquilo del último año.
- **Calentamiento:** un día solo tiene régimen si existen 250 días diarios previos. Forex: los datos empiezan antes de 2010, así que 2010 entra completo. Cripto: empieza en ago-2017 → sin régimen hasta ~mayo de 2018.
- **No se cambian los umbrales** después de ver nada. La única excepción son las relajaciones de §4, fijadas aquí y contadas como pruebas.

**Comprobaciones del régimen (antes de E1):**
- **Prueba de truncado:** para 1.000 días al azar, recalcular la etiqueta cortando los datos en D−1 22:00 UTC. Debe coincidir 1.000/1.000. Si no, es un fallo de CÓDIGO (mira al futuro) y no se sigue.
- Se informa qué % de días cae en cada régimen por mercado y año. Si un régimen sale en < 3 % o > 70 % de los días de forma general, se apunta (y no se toca el umbral).

---

## 2 · Las tres hipótesis (reglas exactas)

### Común a las tres
- **Velas de 4H** construidas desde 1m, alineadas a 22, 02, 06, 10, 14 y 18 UTC (4H completa = ≥ 192 de sus 240 minutos; si no, es un hueco y no da señal).
- **ATR14(4H)** de Wilder sobre las 4H. **SMA20(4H)** sobre los cierres de 4H.
- **Señal** al cierre de una vela; **entrada** a la apertura del minuto siguiente. Si la vela cierra a las 22:00 UTC (rollover), la entrada se retrasa a la apertura de las **23:00 UTC** (se cuenta cuántas).
- **Ejecución:** compras en el ask (bid + spread), ventas en el bid. El SL y el TP de una venta saltan cuando el ask los toca. Todo se comprueba minuto a minuto con 1m. **Si SL y TP caen en el mismo minuto, cuenta como SL.** Si el precio salta más allá del SL (hueco), se llena en la apertura del minuto, peor que el SL.
- **Una posición por mercado y por hipótesis.** Si llega una señal con una abierta, se ignora (se cuenta).
- **Viernes:** toda posición abierta se cierra a las **20:55 UTC del viernes**. Sin entradas en sábado y domingo (tampoco en cripto, como en estudios anteriores).
- **SL siempre puesto desde la entrada.** Nada de promediar, martingala ni "recovery".

### H-T · TENDENCIA: ruptura del canal a favor
- **Base:** ruptura de canal de Donchian (las Tortugas; Hurst, Ooi y Pedersen, [*A Century of Evidence on Trend-Following Investing*](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing), 2017; Moskowitz, Ooi y Pedersen, [*Time Series Momentum*](https://doi.org/10.1016/j.jfineco.2011.11.003), JFE 2012). **Aviso honesto:** esa evidencia es en horizontes de meses; en 4H no hay evidencia seria (Murphy, 18-dic). Aquí se prueba si la condición de régimen la rescata en 4H.
- **Entrada (compra):** día D en TENDENCIA con dirección +1 **y** el cierre de 4H > máximo de los 20 máximos de 4H anteriores (sin contar la vela actual). La venta es simétrica (dirección −1, cierre < mínimo de 20).
- **SL:** 2 × ATR14(4H) desde el precio de entrada.
- **Salida:** sin TP. Stop por canal: si una 4H cierra por debajo del mínimo de las 10 4H anteriores (compra), se sale a la apertura siguiente. O SL. O **salida por tiempo a las 30 velas de 4H** (≈ 5 días). O viernes 20:55.

### H-R · RANGO: vuelta a la media
- **Base:** reversión a corto plazo (Connors y Alvarez, *Short Term Trading Strategies That Work*, 2008, libro; evidencia sobre todo en acciones). En forex, las reglas técnicas han perdido fuerza con el tiempo (Neely, Weller y Ulrich, [*The Adaptive Markets Hypothesis: Evidence from the Foreign Exchange Market*](https://doi.org/10.1017/S0022109009090103), JFQA 2009). Es la hipótesis con menos base y la más parecida a una ya suspendida (OrionONE B).
- **Entrada:** día D en RANGO **y** z = (C(4H) − SMA20(4H)) / ATR14(4H) ≤ −2,0 → **compra**; z ≥ +2,0 → **venta**.
- **SL:** 1,5 × ATR14(4H) desde la entrada.
- **TP:** la SMA20(4H) de la vela de señal (precio fijo). Si el TP queda a menos de 0,5 R de la entrada, la señal se descarta (se cuenta).
- **Salida por tiempo:** 12 velas de 4H (2 días). O viernes 20:55.

### H-V · COMPRESIÓN: ruptura del rango de ayer
- **Base:** la volatilidad llega en rachas y la calma precede a la expansión (Engle, [*Autoregressive Conditional Heteroscedasticity*](https://doi.org/10.2307/1912773), Econometrica 1982; lección 21). Ruptura tras día estrecho NR7 (Crabel, *Day Trading with Short Term Price Patterns and Opening Range Breakout*, 1990, libro).
- **Condición:** el día D está en COMPRESIÓN **y** D−1 es NR7.
- **Entrada:** a las 23:00 UTC del inicio del día D se ponen dos órdenes STOP (OCO): **compra** en H(D−1), **venta** en L(D−1). La primera que se llena cancela la otra. Si ninguna se llena antes de las 20:55 UTC, se cancelan.
- **SL:** el otro extremo del rango de ayer (1 R = rango de D−1 + spread).
- **TP:** 2 R.
- **Salida por tiempo:** 20:55 UTC del mismo día D (intradía: sin swap).
- Las órdenes stop pagan **el doble de deslizamiento**.

### Controles (para todas)
1. **Fuera del régimen:** la MISMA regla con la condición de régimen negada (H-T con la dirección de 20 días pero sin TENDENCIA; H-R con z ≥ |2| pero sin RANGO; H-V con NR7 pero pctATR > 20 %). Si dentro y fuera dan lo mismo, **el régimen no aporta nada**.
2. **Gemela al azar:** mismo mercado, mismo minuto de entrada, misma distancia de SL y TP (en R), misma salida por tiempo, pero la dirección a cara o cruz. 1.000 sorteos, semilla **20261219**.

### Tamaño (riesgo fijo en $)
- **Valor de 0,01 lote (a confirmar en la ficha de MT5 de Vantage ANTES de medir; si no se puede, se marca SIN CONFIRMAR):**
  - Forex: 0,01 lote = 1.000 unidades de la divisa base. El resultado se pasa a USD con el precio del momento (por ejemplo, EURJPY con USDJPY; EURGBP con GBPUSD; exóticos dividiendo por USDxxx).
  - Cripto: 0,01 lote = 0,01 BTC o 0,01 ETH (supuesto por defecto).
- **Riesgo en $ de una operación** = (distancia al SL + spread + deslizamiento) × valor por unidad × unidades.
- **Lote:** se busca el riesgo objetivo de **0,50 $** (lección 6). Lote = máximo múltiplo de 0,01 que no pase 0,50 $; **mínimo 0,01**.
- **Cuándo NO se toma la operación (en la cuenta de 10 $):**
  - si con **0,01 lote** el riesgo pasa de **5 $** (tope de la dueña), **o**
  - si pasa del **50 % del saldo** en ese momento.
  - Se marca "**no cabe**" y se cuenta. Si el riesgo con 0,01 está entre 0,50 y 5 $, se toma pero se marca "**sobre-riesgo**".
- **Dos libros de cuentas, siempre separados:**
  - **Libro R:** todas las señales, en múltiplos de R. Mide si la regla tiene ventaja, sin importar la cuenta.
  - **Libro 10 $:** saldo inicial 10 $, como mucho **una posición abierta a la vez en todos los mercados** (con 5 $ de tope no caben dos). Si dos señales llegan en el mismo minuto, gana la primera de la lista de §5. Cada hipótesis tiene su propio libro: no se combinan (combinar sería otra prueba).

---

## 3 · El EMBUDO (se apunta cuántas pasan en cada etapa, también si es 0)

**Periodos (fijados ahora):**
| Tramo | Fechas | Uso |
|---|---|---|
| DECIDIR | 2010-01-01 → 2018-12-31 (cripto: solo desde que tiene régimen, ~may-2018) | E1, E2 y la elección de variante (§4) |
| VALIDAR (walk-forward anclado) | bloques 2019, 2020, 2021 y 2022 | E3 y E4 |
| EXAMEN | 2023-01-01 → 2026-11-13 forex (fin de HistData) / 2026-11-30 cripto | E5, **una sola vez** |

**Hoja de recuento (obligatoria, una fila por variante; se rellena aunque todo sea 0):**
| Variante | E0 humo | E1 trades | E2 coste | E3 walk-forward | E4 Monte Carlo | E5 examen | Dónde murió | ¿Datos, código o mercado? |
|---|---|---|---|---|---|---|---|---|
| H-T base / R1 / R2 · H-R base / R1 / R2 · H-V base / R1 / R2 · 3 controles | | | | | | | | |

### E0 · Prueba de humo del motor (en curso aparte)
- Además del cruce de medias de prueba: para cada hipótesis, el log debe dar **nº de operaciones, primera y última operación (fecha, precio, SL, TP, salida) y el coste aplicado a cada una**.
- Se reconstruyen **3 operaciones por hipótesis a mano** desde la 1m (la primera, la última y una al azar). Tienen que coincidir al pip.
- Prueba de truncado del régimen (§1): 1.000/1.000.
- **Si falla → CÓDIGO.** No se pasa a E1.

### E1 · Trades mínimos (DECIDIR)
- **Pasa si:** ≥ 300 operaciones dentro del régimen, en ≥ 12 de los 24 pares con ≥ 5 operaciones cada uno. El control fuera del régimen necesita ≥ 100 (si no, se dice "control sin fuerza").
- **Diagnóstico:**
  - **0 operaciones**, o muchas menos que días en régimen → **CÓDIGO** (filtro mal encadenado, zona horaria, velas de 4H mal alineadas).
  - Muchos días con hueco, pares-año que faltan, picos → **DATOS** (se informa cuántas señales se pierden por cada motivo).
  - El régimen existe pero el gatillo casi nunca coincide con él → **la regla es demasiado estricta** (es diseño, no mercado). Solo entonces se miran las relajaciones de §4.

### E2 · Coste real (DECIDIR)
- **Costes de Vantage** (cuenta Standard, 0,01 lote; los mismos que `preregistro_camino_liquidez.md`; se revisan en MT5 antes de medir y, si MT5 da más, se usa el mayor):
  - Spread: EURUSD 1,2 pips; GBPUSD y USDJPY 1,5; AUDUSD, NZDUSD, USDCAD y USDCHF 1,8; cruces sin JPY 2,5; cruces con JPY 3,0; USDSGD 4; USDNOK y USDSEK 30; USDMXN 60; USDZAR 100. BTC 20 $; ETH 2 $.
  - Deslizamiento: 0,2 pips por lado en mayores, 0,5 en el resto del forex, 0,02 % en cripto. **El doble** en órdenes stop y en salidas por SL.
  - Noche: cada rollover (21-22 UTC) que cruza una posición cuesta **1 spread más** (aproximación prudente al swap).
  - **Coste doble:** todo × 2.
- **Pasa si (todas):** media BRUTA > 0; media NETA > 0; media con coste doble > 0; y dentro del régimen ≥ fuera del régimen + 0,03 R.
- **Diagnóstico:**
  - La **gemela al azar** debe dar en bruto ≈ 0 menos nada. Si da claramente distinto de 0 en bruto (|t| > 3) → **CÓDIGO** (mira al futuro, sesgo en la ejecución) o **DATOS** (bid/ask mal tratado).
  - Bruta ≤ 0 → **MERCADO**: no hay ventaja ni antes de pagar.
  - Bruta > 0 pero neta ≤ 0 → **MERCADO + COSTE**: la ventaja existe pero no paga a Vantage. Se informa el coste medio en R por mercado (si pasa de 0,3 R, el SL es demasiado corto para ese mercado).
  - Dentro = fuera del régimen → **el régimen no aporta** (el "contexto" no cambia nada).

### E3 · Walk-forward anclado (VALIDAR, 2019 → 2022)
- Las reglas no tienen perillas, así que el walk-forward prueba **la decisión**: antes de cada año Y, con TODO lo anterior (2010 → Y−1, anclado), la hipótesis está **encendida** si su media neta es > 0; si no, se **apaga** ese año (sus operaciones se apuntan en sombra, no cuentan).
- Cripto entra en 2019.
- **Pasa si (todas):**
  1. Media neta > 0 juntando los 4 años, con p unilateral (error agrupado por semana) < **0,05 / 12 = 0,0042** (§4).
  2. ≥ 3 de 4 años con media neta > 0.
  3. Media > 0 con coste doble.
  4. Media > 0 sin las 5 mejores operaciones.
  5. ≥ 60 % de los mercados con ≥ 10 operaciones, positivos; ningún mercado aporta más del 40 % de la ganancia.
  6. Mejor que la gemela al azar en el percentil ≥ 99,6; mejor que el control fuera del régimen en ≥ +0,03 R.
- **Diagnóstico:**
  - Bien en DECIDIR y mal en todos los años de VALIDAR → **MERCADO** (cambió, o era suerte de 2010-2018).
  - Mal solo en unos pares o meses concretos, y esos pares/meses tienen huecos o picos → **DATOS**.
  - Volver a correrlo da otro número, o el total no cuadra con la suma de los años → **CÓDIGO**.

### E4 · Monte Carlo (con las operaciones de VALIDAR)
- **(a) Reordenar:** 10.000 barajados del orden de las operaciones.
- **(b) Bootstrap por bloques:** 10.000 remuestreos estacionarios por semanas (bloque medio de 4 semanas; Politis y Romano, [*The Stationary Bootstrap*](https://doi.org/10.1080/01621459.1994.10476870), JASA 1994), para respetar que las pérdidas llegan juntas.
- **Horizonte:** el nº de operaciones de un año medio de VALIDAR.
- **Se informa:** caída máxima en R (mediana y peor 5 %), peor racha (peor 5 %), y en el **libro 10 $**: saldo final (mediana y peor 5 %), **P(ruina) = P(saldo ≤ 5 $)** y **P(quiebra) = P(saldo ≤ 1 $ o sin saldo para la operación más pequeña)**.
- **Pasa si:** P(ruina) ≤ 10 %, P(quiebra) ≤ 2 % y mediana del saldo final > 10 $.
- **Además, una cuenta teórica al 1 % de riesgo** (sin lote mínimo), para separar las dos causas:
  - pasa al 1 % pero no con 10 $ → el problema es **el TAMAÑO DE LA CUENTA** (mercado/cuenta), no la regla;
  - falla en los dos → la regla no aguanta sus propias rachas (**MERCADO**);
  - la caída del Monte Carlo sale **menor** que la caída real vista → **CÓDIGO** (el Monte Carlo está mal).

### E5 · Examen 2023 → nov-2026 (una sola vez)
- Solo entran las variantes que pasaron E1-E4. Si ninguna pasó, **el examen no se abre** (se guarda para otra pregunta).
- Se corre una vez, con todo congelado (sha256 del código y de este archivo apuntados antes).
- **Pasa si:** los mismos 6 puntos de E3 en el examen (años = 2023, 2024, 2025 y 2026 hasta noviembre) **y** Sharpe deflactado ≥ 0,95 (Bailey y López de Prado, [*The Deflated Sharpe Ratio*](https://doi.org/10.3905/jpm.2014.40.5.094), JPM 2014) con N = 12 + las pruebas extra que hayan surgido.
- Si pasa → **solo papel/demo en silencio**, con su propio registro. Nunca dinero real directamente.
- **Aviso:** 2023-2026 ya se usó como examen de OTRAS reglas (hipótesis congeladas, camino de liquidez). Estas reglas no se ajustaron con él, pero el equipo ya "ha visto" ese mercado. Se declara.

---

## 4 · "Relajar un filtro a la vez": cuándo sí y cuándo nunca

**Las relajaciones, fijadas ahora (2 por hipótesis, 6 en total):**
| Hipótesis | R1 | R2 |
|---|---|---|
| H-T | ER20 ≥ 0,25 (en vez de 0,35) | ADX14 ≥ 20 (en vez de 25) |
| H-R | z ≤ −1,5 / ≥ +1,5 (en vez de 2,0) | RANGO = ER20 ≤ 0,30 y ADX14 ≤ 25 |
| H-V | pctATR ≤ 35 % (en vez de 20 %) | sin NR7 (solo compresión) |

**Reglas:**
1. **Solo como diagnóstico, en DECIDIR** (y, como dato, en VALIDAR). **Nunca después de abrir el examen.** Nada de rescatar una regla que suspendió E5.
2. **Una a la vez, nunca combinadas.** R1 y R2 juntas no se miden.
3. **Solo se puede PROMOVER** una relajación (que pase a E3 en lugar de la base) si la base murió en **E1 por falta de operaciones**. Si la base murió en E2 o más tarde, la relajación se mide y se informa, pero **no se promueve**: eso sería rescatar.
4. Si dos relajaciones pasan E1+E2, se promueve la que tenga más operaciones (no la que gane más), para no elegir por el resultado.
5. **Corrección por número de pruebas:** se cuentan **desde ya 12 pruebas** = 3 bases + 6 relajaciones + 3 controles fuera de régimen, **se midan o no**. Holm-Bonferroni sobre 12 en E3 y E5 (el primer listón es 0,05/12 = 0,0042). Sharpe deflactado con N = 12.
6. **Un error de código** que obliga a repetir: se corrige, se apunta con fecha y motivo, se repite TODO desde DECIDIR y **suma 1 prueba** (N = 13, 14…).
7. No hay relajaciones nuevas. Si las 6 no bastan, la respuesta es "la regla no da suficientes operaciones", y se apunta.

---

## 5 · Datos

| Grupo | Mercados | Fuente | ¿Entra? |
|---|---|---|---|
| Forex mayores (7) | EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD | HistData 1m, bid, EST fija (UTC = EST + 5 h) | Sí, 2010 → 13-nov-2026 |
| Forex cruces (12) | EURGBP, EURJPY, EURCHF, EURAUD, EURCAD, GBPJPY, GBPCHF, GBPAUD, AUDJPY, AUDNZD, CADJPY, NZDJPY | HistData 1m | Sí |
| Forex exóticos (5) | USDMXN, USDZAR, USDNOK, USDSEK, USDSGD | HistData 1m | Sí |
| Cripto (2) | BTCUSDT, ETHUSDT spot | data.binance.vision 1m (precio del último trade, no bid) | Sí, ago-2017 → nov-2026 (régimen desde ~may-2018) |
| Oro | XAUUSD | HistData 1m | **FUERA**: en el scratchpad solo hay 2019-2024 |
| Índices | SPXUSD, NSXUSD | HistData 1m | **FUERA**: solo 2019-2024 |

- **Carpetas** (en el scratchpad): `revalida_x1/hd` (20 pares, ~2008 → nov-2026), `revision_fx_diario/hd_extra` y `hd` (EUR, GBP, AUD y NZD contra USD), `camino/datos/binance` (BTC y ETH).
- **Oro e índices:** HistData los publica, pero hoy no tenemos DECIDIR (2010-2018) ni el examen completo (2025-2026). Solo entrarían si **antes de E1** se descarga 2010 → nov-2026 completo, y se decide antes de ver ningún resultado. No se meten a medias. Sin oro ni índices, lo que salga vale **solo para forex y cripto**.
- **Antes de medir**, el script lista qué archivo usa por par y año. Si falta un par-año, se dice y queda fuera (no se rellena con Yahoo; lección 20 y 29).
- **Limpieza** (igual que en los preregistros del camino y de las velas seguidas): una vela de 1m es **pico** si su máximo o mínimo se aleja más de 1 ATR diario del cierre anterior y del siguiente; se excluye toda operación que lo contenga. Se excluye el día de forex al que le falte más del 20 % de las velas de 07-17 UTC. Se informa cuántas se pierden por cada motivo.
- **Cripto:** sin bid/ask; se suma el spread aparte y se avisa en cada tabla.
- **Orden de la lista** (para empates en el libro 10 $): el de esta tabla.

---

## 6 · Mi apuesta (antes de medir) y qué cuenta como "encontrar algo"

**Apuesta de Prado:**
- **E0 y E1:** las tres pasan con las reglas base (4H en 24 pares y 9 años da miles de velas). Si alguna muere en E1, será por CÓDIGO, no por mercado.
- **H-T:** bruto algo positivo en cripto y alrededor de 0 en forex; neto negativo en forex por la salida por tiempo y el swap. **Muere en E2 o E3.** Dentro y fuera del régimen, diferencia < 0,03 R.
- **H-R:** bruto ≈ 0; **muere en E2.** Se parecerá a OrionONE B.
- **H-V:** el rango NR7 en compresión es pequeño → el spread pesa mucho en R (sobre todo en cruces y exóticos). **Muere en E2** con coste real; en mayores, quizá bruto positivo.
- **Cuello de botella:** **MERCADO (coste)**, no datos ni código. Probabilidad de que alguna pase E5: **≤ 5 %**.
- **Libro 10 $:** aunque algo pasara, en BTC muchas operaciones serán "no cabe" y en forex "sobre-riesgo". E4 con 10 $ sería el segundo cuello de botella.
- Si me equivoco, mejor: se apunta en LECCIONES.md.

**Qué cuenta como encontrar algo (en simple):**
- **Encontrar una ventaja** = una de las tres reglas gana dinero **después** del spread de Vantage, sigue ganando con el **spread doble**, gana **dentro** de su régimen claramente más que **fuera**, gana a la misma regla con la dirección a **cara o cruz**, sale bien en la mayoría de los **años y pares** de 2019-2022, aguanta el **Monte Carlo** con la cuenta de 10 $ y lo repite en **2023-2026 mirado una sola vez**. Solo entonces: papel en silencio.
- **Encontrar dónde está el problema** también es encontrar algo, y es lo que pidió la dueña:
  - si mueren en E0/E1 → hay que arreglar el **código** o los **datos** antes de probar más ideas;
  - si mueren en E2 → el **mercado** no paga estas ideas con el spread de una cuenta pequeña (y probar 1.000 variantes no lo arreglaría);
  - si pasan E2 y mueren en E3 → lo de 2010-2018 era **suerte o un mercado que ya cambió**;
  - si mueren solo en E4 con 10 $ → la idea puede servir, pero **la cuenta es demasiado pequeña** para aguantar sus rachas.
- **No cuenta:** un gráfico bonito de un caso que salió bien, una relajación que "arregla" la regla después de verla fallar, ni un resultado que solo sale en un par o en un año.

**Antes de medir hace falta:**
1. Que la dueña diga "sí, estas son las tres preguntas".
2. Spreads y valor de 0,01 lote revisados en MT5 de Vantage y apuntados.
3. E0 terminado (el motor de humo, aparte).
4. Decidir si se descarga oro e índices completos (o quedan fuera para siempre en este estudio).
5. sha256 de este archivo y del código, apuntados antes de abrir VALIDAR y otra vez antes del examen.
