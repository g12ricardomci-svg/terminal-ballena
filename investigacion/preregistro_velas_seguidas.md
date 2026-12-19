# Preregistro: "después de 3 o 4 velas del mismo color viene el rechazo" (Prado, 19-dic-2026)

Escrito ANTES de tocar datos para esta pregunta. Nadie del equipo ha contado todavía ninguna racha ni ha mirado ningún resultado.
Este documento no cambia el bot.

## 0 · De dónde venimos y qué pide la dueña
- **Lo que pide la dueña:** "después de 3 o 4 velas del mismo color (por ejemplo, verdes) viene el rechazo y va hacia abajo; lo usan para scalping; verifícalo".
- **Parecido conocido:** "el orden de los pares de velas de 1 minuto" de Tony Zagan (opciones binarias a 1 minuto, IQ Option). Sus reglas exactas no son públicas (`tony_zagan_fuentes.md`, REGISTRO 18-dic). Aquí NO se prueba "el método de Tony", solo la frase de la dueña, escrita en reglas.
- **Cómo opera ella:** CFDs en Vantage, cuenta de 10 $, lote 0,01, desde el iPhone. Por eso lo que cuenta es el resultado con spread de Vantage, no el de una binaria.
- **Memoria (Graham):** en REGISTRO.md no hay ningún estudio de rachas de velas del mismo color. Lo más cercano: la lección 21 (la VOLATILIDAD llega en rachas), que habla del tamaño, no del color. No se repite nada.
- **Lo que ya sabemos y pesa aquí:**
  - Lección 5: en marcos cortos el spread manda (en 3m/5m, con SL de 1,5 ATR, el spread se comía del 43 al 108 % del riesgo).
  - Lección 1 y 14: intentar adivinar el giro es de donde salen las pérdidas.
  - Lección 29: una ventaja "demasiado buena" puede ser un fallo de datos.
- **Riesgo principal (específico de esta idea):** en 1 minuto, una parte del "rechazo" puede ser un efecto del propio dato y no del mercado. En cripto (Binance da el precio del último trade) el precio salta entre comprador y vendedor, y eso fabrica giros aparentes que con spread no se pueden cobrar. Por eso la P2 (con costes) manda sobre la P1.

---

## 1 · Datos (lista cerrada)
| Grupo | Mercados | Fuente | Uso |
|---|---|---|---|
| Forex mayores (7) | EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD | HistData 1m (bid) | sí |
| Forex cruces (12) | EURGBP, EURJPY, EURCHF, EURAUD, EURCAD, GBPJPY, GBPCHF, GBPAUD, AUDJPY, AUDNZD, CADJPY, NZDJPY | HistData 1m (bid) | sí |
| Forex exóticos (5) | USDMXN, USDZAR, USDNOK, USDSEK, USDSGD | HistData 1m (bid) | sí |
| Cripto (2) | BTCUSDT, ETHUSDT spot | data.binance.vision 1m (último trade), ya en `scratchpad/camino/datos/binance` | sí, desde ago-2017 |
| Oro (1) | XAUUSD | HistData 1m | **FUERA**: hoy solo hay 2019-2024. Solo entraría con 2010 → nov-2026 completo, y se decide ANTES de medir. No se mete a medias. |

- **Carpetas de forex:** `scratchpad/revalida_x1/hd` (20 pares), `scratchpad/revision_fx_diario/hd_extra` y `scratchpad/hd` (EUR, GBP, AUD, NZD contra USD). Antes de medir, el script lista qué archivo usa por par y año; si un par-año falta, se dice y ese par-año queda fuera (no se rellena).
- **Índices:** fuera (no se pidieron; meterlos sería un dardo más).
- **Corte diario:** 22:00 UTC para todos los mercados.
- **Limpieza (igual que en `preregistro_camino_liquidez.md`):**
  - **Picos:** una vela de 1m es pico si su máximo o su mínimo se aleja más de 1 ATR diario (14) del cierre anterior Y del siguiente. Se excluye toda señal cuya racha, vela de señal u operación contenga un pico. El dato no se corrige.
  - **Días incompletos (forex):** se excluye el día si le falta más del 20 % de las velas de 1m entre 07 y 17 UTC.
  - Se informa cuántas señales se pierden por cada motivo.
- **Precios:** en forex, todas las velas se construyen con el bid; los costes se suman aparte (§5). En cripto, con el último trade (es lo que hay) y se avisa en cada tabla.

## 2 · Temporalidades y construcción de velas
- **1m, 3m, 5m y 15m**, todas construidas desde 1m, alineadas al reloj UTC (3m: :00, :03, :06…; 5m: :00, :05…; 15m: :00, :15, :30, :45).
- Apertura = apertura del primer minuto; cierre = cierre del último; máximo y mínimo = extremos de sus minutos.
- **Vela completa:** en 3m, 5m y 15m hace falta tener al menos el 80 % de sus minutos (3m: los 3; 5m: ≥ 4; 15m: ≥ 12). Una vela incompleta es un **hueco**.
- **Huecos y fines de semana:** un hueco, o un salto de tiempo mayor que una vela (por ejemplo, el fin de semana en forex, o un minuto que falta en 1m), **ROMPE la racha**. Ninguna racha cruza un hueco.

## 3 · El patrón exacto (fijado ahora)
- **Color de una vela:** verde si cierre > apertura; roja si cierre < apertura; **doji** si cierre = apertura (igualdad exacta del precio, sin tolerancia).
- **El doji ROMPE la racha** (cuenta como "otro color").
- **Racha de N:** las últimas N velas cerradas son todas verdes (o todas rojas), consecutivas, sin huecos.
- **"Exactamente N" (la ÚNICA definición que se prueba):** al cierre de la vela de señal, la racha mide EXACTAMENTE N contando hacia atrás. Es decir: las N últimas velas son del mismo color y la vela N+1 hacia atrás es de otro color, doji o hueco.
  - Así hay **una sola señal por racha y por N**: con N = 3 se entra al cerrar la 3.ª vela; con N = 4, al cerrar la 4.ª.
  - **"Al menos N" queda DESCARTADO** como regla operable: volver a entrar en la 5.ª, 6.ª… vela después de perder es la secuencia del "gale" sin doblar, y está fuera del espíritu de §8. Solo se mostrará, como dato descriptivo, la curva P(color contrario) para rachas de 1 a 8 (sin prueba ni aprobación).
- **N ∈ {3, 4}.** No se prueba ningún otro N.
- **Señal:** al cierre de la N-ésima vela. **Entrada:** a la apertura de la vela siguiente.
- **Dirección principal ("CONTRA"):** tras N verdes se vende; tras N rojas se compra.
- **Control ("A FAVOR"):** la dirección contraria, con exactamente la misma geometría.
- **Horario:** no se abre nada entre 21:00 y 23:59 UTC (rollover y spreads anchos). Toda posición abierta se cierra a la fuerza a las 20:55 UTC. Sin swap, entonces.

## 4 · Las dos preguntas
### P1 · Descriptiva: ¿después de la racha viene más a menudo la vela del color contrario?
- **Medida:** P(contrario) = nº de señales cuya vela siguiente es del color contrario / nº de señales. Los doji siguientes cuentan en el denominador como "no contrario" (también se informa sin ellos).
- **Bases (por mercado, temporalidad y bloque de fechas):**
  1. **Base incondicional:** probabilidad de que una vela cualquiera (no doji, con la siguiente sin hueco) vaya seguida de una del color contrario. Mismo tratamiento de los doji. Mismo horario.
  2. **Gemela N−1:** la misma medida para rachas de exactamente N−1 (2 para N = 3; 3 para N = 4). Sirve para saber si "3 o 4" es especial o si da igual 2.
  3. **Momentos al azar:** 1.000 sorteos (semilla 20261219) de cierres al azar del mismo mercado, temporalidad, año y bloque horario (00-07, 07-12, 12-17, 17-21 UTC), en la misma cantidad que las señales; se mide si la vela siguiente es del color contrario a la de ese cierre. Debe salir igual que la base 1; si no, hay un fallo de código y no se sigue.
- **Efecto P1 = P(contrario | racha) − base 1**, en puntos porcentuales.
- **Error estándar** agrupado por día de mercado (corte 22 UTC), con todos los mercados de ese día en el mismo grupo (se mueven juntos).
- **Familia P1:** N (2) × temporalidad (4) = **8 pruebas**. Umbral: p unilateral < 0,05 / 8.

### P2 · Operable: operar en contra de la racha, con costes reales
Tres variantes de salida, fijadas ahora (todas con SL puesto desde la entrada, regla fija del equipo):

| Variante | Salida | SL | TP | R |
|---|---|---|---|---|
| **V1 "binaria"** | al cierre de la vela siguiente (la de entrada) | de protección a 1 × ATR(14) de esa temporalidad | ninguno | 1 × ATR(14) |
| **V2 "extremo"** | SL o TP; si nada, al cierre de la 10.ª vela | en el extremo de la racha: para una venta tras verdes, el máximo de las N velas; para una compra tras rojas, el mínimo. En la variante A FAVOR, el extremo opuesto de la racha | 1R | distancia entrada → SL |
| **V3 "ATR"** | SL o TP; si nada, al cierre de la 10.ª vela | 1 × ATR(14) de esa temporalidad | 1R | 1 × ATR(14) |

- **ATR(14):** de Wilder, con velas cerradas de esa temporalidad hasta la vela de señal, sobre el bid.
- **V2 sin filtro de tamaño:** no se descarta ninguna señal por tener una R pequeña (eso es justo lo que hay que ver: cuánto pesa el coste). Solo se descarta si la entrada ya queda más allá del SL (hueco); se cuenta cuántas.
- **Ejecución:**
  - Orden a mercado a la apertura de la vela siguiente. Las compras se llenan en el ask (bid + spread); las ventas en el bid. El SL y el TP de una venta saltan cuando el ask los toca.
  - SL y TP se comprueban minuto a minuto con la 1m. **Si SL y TP caen en el mismo minuto, cuenta como SL.** En 1m, si la propia vela de entrada toca SL y TP, cuenta como SL.
  - Una sola posición por mercado y temporalidad a la vez: si llega una señal con una posición abierta, se ignora (se cuenta cuántas).
- **Familia P2:** N (2) × temporalidad (4) × variante (3) × dirección (CONTRA / A FAVOR) = **48 combinaciones**. Umbral de Bonferroni: p unilateral < 0,05 / 48 ≈ 0,00104 (|z| ≳ 3,08).
- **Referencia binaria (solo informativa, no aprueba nada):** en V1 se informa el % de acierto y se compara con el que haría falta en una binaria que paga el 80 % (55,6 %) y el 90 % (52,6 %). Ella no opera binarias; el veredicto sale del CFD.

## 5 · Costes de Vantage (cuenta Standard, 0,01 lote) — el valor MAYOR razonable
Valores a comprobar en MT5 de Vantage ANTES de medir; si MT5 muestra un spread más alto en horario normal, se usa el más alto.
- **Spread (por operación, ida y vuelta):**
  - EURUSD 1,2 pips; GBPUSD 1,5; USDJPY 1,5; AUDUSD, NZDUSD, USDCAD, USDCHF 1,8.
  - Cruces sin JPY 2,5 pips; cruces con JPY 3,0 pips.
  - USDSGD 4 pips; USDNOK y USDSEK 30 pips; USDMXN 60 pips; USDZAR 100 pips.
  - BTC 20 $; ETH 2 $.
- **Deslizamiento (scalping con orden a mercado desde el móvil, por eso más que en el estudio del camino):** 0,3 pips por lado en mayores, 0,6 por lado en el resto del forex, 0,03 % por lado en cripto. Las salidas por SL pagan el doble de deslizamiento.
- **Sin comisión** (cuenta Standard). Sin swap (nada cruza las 21 UTC).
- **Coste en R:** para cada combinación se informa el coste medio en R y su mediana, por mercado y temporalidad. En 1m se espera que sea enorme; se dice tal cual.
- **Coste doble:** todo lo anterior × 2. Obligatorio informarlo.
- **Cuenta de 10 $:** se informa qué fracción de operaciones tiene 1R ≤ 0,50 $ con 0,01 lote. "Operable" = paga los costes; si además cabe en 10 $, se dice aparte. No se cambia la regla para que quepa.

## 6 · Partición
| Bloque | Fechas | Uso |
|---|---|---|
| DECIDIR | 2010-01-01 → 2018-12-21 (cripto desde sep-2017, tras 15 días de calentamiento del ATR diario) | qué combinaciones siguen |
| VALIDAR | 2019-01-02 → 2022-12-21 | confirmar y elegir las que van al examen |
| EXAMEN | 2023-01-02 → 13-nov-2026 (forex, fin de HistData) / 30-nov-2026 (cripto) | se abre UNA vez, al final, con todo congelado |

- **Embargo:** fuera las señales entre el 22-dic y el 1-ene de cada frontera (las operaciones duran como mucho 10 velas de 15m; sobra).
- **Declaración honesta de uso previo:** ningún bloque es virgen.
  - 2023-2026 se usó en el imán de liquidez, las hipótesis congeladas, X1, el diario de forex y el estudio del camino de la liquidez.
  - 2019 → nov-2024 fue examen de "inicio de tendencia", de las salidas y de Orión.
  - 2010-2026 de los 24 pares + BTC/ETH en 1m se usó entero en el estudio del camino.
  - Lo que nunca se ha medido es ESTA pregunta (color de velas seguidas). El examen cuenta como "datos ya vistos para otras preguntas", no como datos nuevos. Por eso los listones son duros.
- **Congelado:** antes de abrir VALIDAR se guarda el código con su sha256 en REGISTRO.md; antes del EXAMEN, otra vez, con la lista de combinaciones que pasan.

## 7 · Criterios (fijos; TODOS a la vez)
### Paso por bloques (P1 y P2)
- **DECIDIR:** efecto del signo esperado, p < 0,05 / tamaño de su familia (8 en P1, 48 en P2), y al menos **2.000 señales** (P1) o **1.000 operaciones** (P2). En P2, además, media neta en R > 0.
- **VALIDAR:** mismo signo, p < 0,05 / nº de supervivientes de DECIDIR, ≥ 500 operaciones, y positivo en ≥ 60 % de los mercados con ≥ 30 operaciones.
- **Al EXAMEN pasan como mucho 5 combinaciones de P2:** las de mayor z en VALIDAR (orden fijado ahora). Las de P1 que sobrevivan pasan todas (son 8 como máximo).

### Hallazgo DESCRIPTIVO (P1) — en el EXAMEN
1. Efecto ≥ +1,0 punto sobre la base 1 y p < 0,05 / 8 (agrupado por día).
2. Positivo en ≥ 70 % de los mercados con ≥ 300 señales y en ≥ 3 de los 4 años (2023, 2024, 2025, 2026 parcial).
3. Sigue > 0 quitando el grupo que más aporta (mayores / cruces / exóticos / cripto). Se informa aparte "solo forex": si solo sale en cripto, se etiqueta como "posible efecto del dato" (rebote comprador-vendedor), no como patrón.
4. Etiqueta extra **"la racha importa"** solo si además supera a la gemela N−1 en ≥ 1 punto con p < 0,05.

### Hallazgo OPERABLE (P2) — en el EXAMEN
1. ≥ 300 operaciones (si no: "sin veredicto").
2. **Media neta en R > 0** con los costes de §5 y p unilateral (agrupado por día) < 0,05 / 48.
3. **Sharpe deflactado** (Bailey y López de Prado) ≥ 0,95, con N de pruebas = 48 + 8 = 56 (se cuentan todas, también las de P1 y las del control A FAVOR).
4. Media > 0 con el **coste doble**.
5. Media > 0 **sin las 5 mejores** operaciones (y se informa también sin el 1 % mejor).
6. **≥ 3 de 4 años** del examen positivos.
7. **≥ 60 % de los mercados** con ≥ 30 operaciones, positivos; ningún mercado aporta más del 40 % de la ganancia.
8. Por encima del **p99 de la gemela al azar**: mismos mercado, temporalidad, año y bloque horario, misma cantidad de operaciones, misma variante de salida y la misma distribución de R (en ATR), con la dirección a cara o cruz; 1.000 sorteos, semilla 20261219.
9. **Mejor que su control A FAVOR** en ≥ +0,03 R por operación. Si CONTRA y A FAVOR pierden lo mismo, lo que manda es el coste, no la racha.
10. Mismo signo en las horas de Londres (07-12), Nueva York (12-17) y el resto (00-07 y 17-21). No hace falta que pase en cada una; solo que el signo no se dé la vuelta.

### Qué NO pasa
- Pasar en VALIDAR y no en el EXAMEN = NO PASA.
- Pasar P1 y no P2 = "DESCRIPTIVO": sirve para leer el gráfico, no para operar (como las lecciones 19 y 26).
- Ganar solo "como binaria" (V1 por encima del 52,6 %) y no con el spread de Vantage = NO PASA para ella.

## 8 · Prohibido (sin excepciones)
- **Martingala / "gale"** (doblar o repetir la entrada tras perder), **promediar** a la contra, "recovery" o cubrir sin SL.
- **Rescatar después de ver el examen:** otro N, "solo 1m", "solo Londres", "solo EURUSD", quitar mercados o años, filtrar por tamaño de vela, añadir mechas o niveles… Cualquier idea nueva va a un preregistro NUEVO con datos que este estudio no haya tocado (hoy no los hay).
- Abrir el EXAMEN más de una vez o mirar un trozo antes (un mercado, un año).
- Cambiar la definición de color, del doji, de los huecos, de las variantes o de los costes una vez visto DECIDIR. Si hay un error de código: se corrige, se apunta con fecha y porqué y se repite TODO desde DECIDIR; el error cuenta como dardo.
- Presentar como hallazgo un gráfico bonito de una racha que giró.

## 9 · Controles antes de medir
- **Mirada al futuro:** en 1.000 señales al azar (semilla 20261219) se recalcula todo con los datos CORTADOS en el cierre de la vela de señal: el color de las N velas, la regla "exactamente N", el ATR y el SL deben coincidir exactamente.
- **Velas agregadas:** en 200 velas de 3m, 5m y 15m al azar, la apertura, el máximo, el mínimo y el cierre deben coincidir con una agregación hecha a mano con otro código.
- **Base 1 = momentos al azar** (ver P1); si difieren en más de 0,3 puntos, hay un fallo y no se sigue.
- **Revisión visual (paso 4b de EQUIPO.md):** Aronson dibuja 10 señales al azar de DECIDIR (sin decir si ganaron), mezclando temporalidades. La dueña marca sí / no / dudo. Si menos de 7 de 10 son "sí, eso es lo que yo veo", no se mide: primero se corrige la regla (por ejemplo, si para ella una vela diminuta no cuenta como "verde"). Esa corrección se escribe aquí antes de medir.
- **Spreads en MT5** comprobados y apuntados.
- **Presupuesto:** ~26 mercados × ~3,5 M velas de 1m; se procesa un mercado cada vez, 4 en paralelo. Si pasa de 6 h de máquina, se para y se informa.

## 10 · La apuesta de Prado (escrita antes, para calificarla después)
- **P1:**
  - En forex 1m habrá un poco más de giro que la base (entre +0,5 y +2 puntos), por cómo se forma el precio minuto a minuto. En 15m será casi cero.
  - En cripto 1m el "giro" saldrá mayor, pero será sobre todo el rebote comprador-vendedor del dato de Binance, no un patrón cobrable.
  - La gemela N−1 (rachas de 2) dará casi lo mismo que 3 o 4: el número "3 o 4" no tiene nada especial.
- **P2:**
  - En 1m y 3m, el coste medio será de 0,5 a 1,5 R (forex mayores) y más en cruces y exóticos: todas las combinaciones pierden, CONTRA y A FAVOR.
  - En 5m y 15m, cerca de cero antes de costes y entre −0,05 y −0,25 R después.
  - Como "binaria", el acierto en V1 rondará el 50-52 %: por debajo del 52,6 % que haría falta incluso con pago del 90 %.
  - Ninguna combinación pasa el coste doble.
- Si me equivoco, mejor: se apunta en LECCIONES.md.

---

## Qué cuenta como encontrar algo (para la dueña, en simple)
- **Qué vamos a mirar:** todas las veces, desde 2010, en que salieron 3 o 4 velas seguidas del mismo color en 1, 3, 5 y 15 minutos, en 24 pares de forex, BTC y ETH. Son millones de rachas.
- **La regla, tal cual la entendimos:** cuando cierra la 3.ª (o la 4.ª) vela verde seguida, vendes al abrir la siguiente; con rojas, compras. Una vela sin cuerpo corta la racha. Solo una entrada por racha: si sigue subiendo, NO se vuelve a entrar (eso sería "gale").
- **Primera pregunta: ¿de verdad viene el rechazo?** Una vela del color contrario sale "casi la mitad de las veces" de todas formas. Encontrar algo es que, después de la racha, salga claramente MÁS a menudo que en cualquier vela normal, en casi todos los mercados y casi todos los años.
- **Segunda pregunta: ¿se puede cobrar en Vantage?** Aunque el rechazo exista, en 1 minuto el spread se puede comer todo lo que se mueve una vela. Por eso se cuenta cuánto cuesta cada operación en R y se compara la regla con lo mismo a cara o cruz y con lo mismo al revés (a favor de la racha). Si las dos pierden igual, quien gana es el spread, no la racha.
- **Para decir "funciona" tiene que:** ganar después del spread de Vantage, seguir ganando con el spread doble, no depender de 5 operaciones de suerte, salir bien en la mayoría de los mercados y de los años, y volver a salir bien en 2023-2026, mirado UNA sola vez.
- **Ojo con las binarias:** que salga bien "como binaria" no basta, porque tú operas CFDs con spread. Y nunca se arregla una racha que falla entrando otra vez o doblando (martingala): eso es lo que vacía cuentas pequeñas.
- **Si no sale nada, también es una respuesta:** querrá decir que el rechazo tras 3-4 velas es una moneda al aire o demasiado pequeño para pagar el spread, y que lo que enseñan para scalping se ve bien en las capturas elegidas (lección 3), no en todas las velas.
- **Antes de medir hace falta:** que digas "sí, esa es mi regla", revisar 10 dibujos de rachas reales, y comprobar los spreads en MT5.
