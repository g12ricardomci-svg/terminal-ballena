# Prerregistro: las señales de "Mapa Jefa v7.0" (modo Confluencia) con velas reales y costes de Vantage (Aronson, 19-dic-2026)

**Borrador para que la dueña lo apruebe.** Escrito ANTES de medir ningún resultado. No cambia el bot y no se hace commit.

**Qué se ha mirado ya (declaración honesta):**
- E0 (mecánica) en EURUSD 1H 2011-2013. Ahí se vio cómo acabaron **4 operaciones** (3 por SL y 1 por TP3), porque comprobar la ejecución a mano lo exige.
- El **nº de señales** por mercado y temporalidad en DECIDIR, y cuántas no se pueden operar (SL dentro del spread, rollover, sin precio).
- Ningún R medio, ningún % de aciertos y ningún dato de VALIDAR ni del EXAMEN. Los datos de E0 y del recuento se cargaron con corte duro en el fin de DECIDIR.

## 0 · La pregunta y de dónde venimos

- **Lo que pide la dueña:** "que el código me muestre la entrada con los TP según toda la información del mercado".
- **Ese código ya existe:** el indicador `tradingview/mapa_institucional_senales.pine` **v7.0** (sha256 `b4288f14…0a4`). Junta en una sola señal todo lo que el equipo ha construido: liquidez, FVG, intención (DOL), EMA 144, filtro IA, barridos y temporalidad mayor.
- **La pregunta:** ¿esas señales, tal cual, con sus valores por defecto, ganan dinero después del spread de Vantage y mejor que el azar? ¿Y los "puntos de confluencia" añaden algo frente al gatillo solo?
- **Lo que ya sabemos y pesa en contra:**
  - Lección 26: el mapa de liquidez dice dónde están los stops, no adónde va el precio.
  - Lección 30: la liquidez marca el DÓNDE, no el CAMINO.
  - Lecciones 31-33: en velas cortas el spread se come las ventajas pequeñas.
  - Lección 5: en 15m el spread manda.
  - Lección 32: con 10 $, el 4H de forex arriesga 3-4 $ por operación.
- **Lo que es nuevo y justifica medirlo:**
  - Nunca se midió la COMBINACIÓN: retesteo de un FVG vivo + puntos + TP en la escalera de liquidez.
  - Es exactamente la herramienta que la dueña tiene en pantalla. Si no funciona, conviene saberlo antes de operar con ella.

## 1 · La hipótesis (una sola frase)

**H:** las señales de v7.0 (modo Confluencia, valores por defecto, puntos ≥ 3) dan una media **neta > 0 R** después del coste real de Vantage. Además:
- ganan a su **gemela al azar** (misma vela, misma distancia de SL y TP, dirección al azar);
- ganan a la **misma regla sin puntos** (solo el gatillo).

## 2 · Las reglas exactas

### 2.1 · La especificación es el Pine
La especificación es `tradingview/mapa_institucional_senales.pine` v7.0 con **todos los inputs por defecto**. El port a Python, vela a vela, está en `investigacion/confluencia_v7/codigo/v7.py`. En llano:
- **Zonas de liquidez:** pivotes con longitud según la temporalidad: **10 en 15m, 12 en 1H y 10 en 4H**.
  - Un pivote solo existe cuando ya han pasado esas velas a su derecha.
  - EQH/EQL si dos pivotes seguidos están a ≤ 0,15 ATR.
  - Como mucho 12 zonas por lado.
  - Una zona se borra cuando el precio la toca. Si la vela que la toca cierra de vuelta, cuenta como **barrido**.
- **FVG con desplazamiento:** hueco de 3 velas cuya vela del medio tiene cuerpo > 0,8 ATR (y volumen > media de 20 si hay volumen).
  - Vive mientras no se rellene. Como mucho 6 (se van los más viejos).
- **Intención:** la mayoría de los FVG vivos. Si hay empate, manda el último FVG.
- **Gatillo:** una vela vuelve a un FVG vivo a favor (nacido antes de esa vela), no lo rellena y cierra a favor (alcista: mínimo ≤ techo, cierre > suelo y cierre > apertura).
- **Puntos (0-5):**
  1. Intención a favor.
  2. Cierre del lado bueno de la EMA 144.
  3. EMA(EMA(c,13),8) frente a EMA(EMA(c,200),2).
  4. Barrido a favor en las últimas 20 velas.
  5. Temporalidad mayor: close[1] frente a EMA50[1], de la vela mayor anterior ya cerrada.
  - **Hacen falta ≥ 3 puntos.**
- **SL:** más allá del FVG tocado + 0,1 ATR, con un riesgo mínimo de 0,5 ATR.
- **TP:** las 3 zonas de liquidez vivas más cercanas a ≥ 0,8 R. Si faltan, se rellenan con +1 R. **Solo hay señal si el TP3 está a ≥ 2 R.**
- **Una operación a la vez**, según el seguimiento del propio indicador: se libera al tocar el SL o el TP3 en las velas del gráfico.
- **Entrada:** al cierre de la vela de la señal.

### 2.2 · Lo que el Pine no dice y se fija AQUÍ (antes de los datos)
- **Cómo se puntúan TP1, TP2 y TP3** (el Pine no cierra nada a medias):
  - **Vista principal (decide):** **tres tercios iguales**, que se cierran en TP1, TP2 y TP3. Lo que queda abierto sigue con el **SL original** (no se mueve a break-even).
  - **Vistas secundarias (se informan, NO deciden):** "todo en TP1" (toda la posición sale en TP1 o en el SL) y "todo en TP3".
- **SL y TP en el mismo minuto de 1m → cuenta como SL** (prudente). Se informa cuántas veces pasa.
- **Orden dentro de la vela:** se resuelve con la 1m (minuto a minuto). Solo queda la duda dentro del mismo minuto (regla anterior).
- **Sin salida por tiempo** (el Pine no tiene). Si una operación sigue abierta al final de un tramo, se cierra en el último minuto del tramo y se marca "fin de tramo".

### 2.3 · Decisiones de implementación (IMPL), declaradas
| # | Decisión | Por qué / riesgo |
|---|---|---|
| 1 | Velas por slots de reloj UTC; 4H alineada a 22-02-06-10-14-18 UTC (como el MT5 de Vantage, servidor GMT+2/+3). Solo cuentan las velas con ≥ 80 % de sus minutos | Igual que los estudios anteriores. TradingView puede alinear distinto (pregunta abierta 3) |
| 2 | Temporalidad mayor automática del Pine: 15m → 4H, 1H → 4H, 4H → D. El día cierra a las 22:00 UTC (también en cripto) | Vantage MT5. En TradingView-Binance el día de cripto cierra a las 00 UTC |
| 3 | Volumen: el forex de HistData no trae volumen (todo 0) → se trata como `na` y el filtro de volumen no actúa. En cripto, volumen real de Binance | En TradingView-Vantage hay volumen de ticks: con él saldrían menos FVG (pregunta abierta 2) |
| 4 | `ta.pivothigh` con máximos iguales: gana el de la izquierda (estricto a la izquierda, ≥ a la derecha) | No se puede comprobar sin TradingView. Afecta a muy pocos pivotes |
| 5 | EMAs y ATR con semilla SMA (como `ta.rma`). Calentamiento de 1.000 velas antes de la primera señal | Con 1.000 velas la semilla no cambia nada visible |
| 6 | La ocupación "una a la vez" sigue al indicador (velas del gráfico, sin spread). La ejecución con costes es aparte, en 1m | Lo que la dueña vería en pantalla. Si la ejecución real sigue abierta cuando el indicador ya da otra señal (raro, solo en ventas por el spread), en el libro R se toman las dos y se cuentan los solapes |

### 2.4 · Ejecución con costes (motor validado de tres regímenes + corrección de indec.py)
- **Entrada:** apertura del primer minuto tras el cierre de la vela de la señal (si llega en ≤ 60 min; si no, "sin precio").
  - Compras en el ask (bid + spread) + deslizamiento. Ventas en el bid − deslizamiento.
- **SL y TP son los NIVELES del indicador.** El SL y el TP de una compra saltan con el bid; los de una venta, con el ask.
  - Si hay hueco más allá del SL, se llena en la apertura del minuto (peor).
  - El TP nunca mejora.
- **SL dentro del spread** (el lado que dispara el SL ya está en el SL o más allá al entrar): MT5 rechaza la orden → **no se opera** y se cuenta. Es la corrección del 19-dic de `indec.py`: antes el motor salía al nivel del SL, mejor que el mercado.
- **Rollover:** si la vela cierra entre las 21:55 y las 23:00 UTC, la entrada se retrasa a la apertura de las 23:00 (misma regla que tres regímenes).
- **1 R = riesgo que muestra el indicador** = |cierre de la vela − SL|. Todo se expresa en ese R.

## 3 · Mercados, temporalidades y cuenta

- **Mercados:**
  - 24 pares de forex: 7 mayores, 12 cruces y 5 exóticos. HistData 1m bid, 2009 → 13-nov-2026.
  - BTCUSDT y ETHUSDT: Binance 1m (último trade; el spread se suma aparte), ago-2017 → nov-2026.
- **Fuera:** oro e índices. En el disco solo hay 2019-2024: no hay DECIDIR ni el examen completo. Lo que salga vale **solo para forex y cripto**.
- **Temporalidades:** **15m, 1H y 4H**. Son las que usa la dueña; las tres se miden por separado. Aviso previo:
  - En 15m el spread pesa mucho (lección 5).
  - En 4H el riesgo en $ con 0,01 lote es grande para 10 $ (lección 32).
- **Cuenta de la dueña:** Vantage CFD, 10 $, lote mínimo 0,01, tope de pérdida 5 $ por operación.
  - **Problema práctico:** 0,01 lote no se puede partir en tercios. Para cerrar por tercios hace falta 0,03 lote, el triple de riesgo en $. Ver §6 (E4) y la pregunta abierta 1.
- **Valor de 0,01 lote:**
  - Forex: 1.000 unidades de la divisa base, pasadas a USD con el precio del momento.
  - Cripto: 0,01 BTC / 0,01 ETH.
  - SIN CONFIRMAR en la ficha de MT5 de Vantage.

## 4 · Tramos

| Tramo | Fechas | Uso |
|---|---|---|
| DECIDIR | 2010-01-01 → 2018-12-21 (cripto: desde ago-2017 + 1.000 velas de calentamiento) | E1, E2 |
| VALIDAR | 2019, 2020, 2021 y 2022 (cada año de 02-ene a 21-dic; embargo del 22-dic al 1-ene) | E3, E4 |
| EXAMEN | 2023-01-02 → 13-nov-2026 (forex) / 30-nov-2026 (cripto) | E5, **una sola vez**, con candado |

- **Candado del examen:** antes de abrirlo se apuntan en REGISTRO.md el sha256 del Pine, del código y de este archivo. El código de carga ya corta en 2023-01-01 (`base.cargar`), así que nada del examen se lee antes.
- **Aviso:** 2023-2026 ya se usó como examen de OTRAS reglas. El equipo "ha visto" ese mercado, aunque nunca con esta regla.

## 5 · Costes de Vantage (tablas de `preregistro_camino_liquidez.md` y tres regímenes)

- **Spread:**
  - EURUSD 1,2 pips.
  - GBPUSD y USDJPY 1,5.
  - AUDUSD, NZDUSD, USDCAD y USDCHF 1,8.
  - Cruces sin JPY 2,5; cruces con JPY 3,0.
  - USDSGD 4; USDNOK y USDSEK 30; USDMXN 60; USDZAR 100.
  - BTC 20 $; ETH 2 $.
- **Deslizamiento:** 0,2 pips por lado en mayores, 0,5 en el resto del forex, 0,02 % en cripto. **El doble en las salidas por SL.**
- **Noche:** cada 21:00 UTC que cruza un tercio abierto le cuesta 1 spread (aproximación prudente al swap).
- **Coste doble:** todo × 2 (prueba de aguante).
- Se revisan en MT5 antes de E2; si MT5 da más, se usa lo mayor.

## 6 · El embudo (se rellena aunque todo sea 0)

**Hoja de recuento:** una fila por temporalidad (15m, 1H, 4H) y sus controles (gemela, sin puntos).
Columnas: E0 · E1 · E2 · E3 · E4 · E5 · dónde murió · ¿datos, código o mercado?

### E0 · Humo — HECHO, PASA (`confluencia_v7/log_e0.md`)
- Port A y port B independiente: idénticos vela a vela (gatillo y puntos) y en la lista de señales.
- Truncado 10/10.
- 4 señales comprobadas a mano, con la ejecución en 1m.

### E1 · Hay operaciones (DECIDIR)
- **Pasa una temporalidad si:** ≥ 300 operaciones operables, en ≥ 12 de los 24 pares con ≥ 30 cada uno.
- **Una celda** (mercado × temporalidad) se evalúa sola solo si tiene ≥ 30 operaciones. Si no, va como "sin fuerza" y solo cuenta en el total.
  - Ya se sabe por el recuento: BTC 4H y ETH 4H tienen ~20 → "sin fuerza" en DECIDIR.
- **Se informa:**
  - nº de "SL dentro del spread", "rollover", "sin precio" y "solapes";
  - nº de "SL y TP en el mismo minuto";
  - % de TP rellenados con R;
  - riesgo en ATR.

### E2 · Gana tras el coste real (DECIDIR)
Pasa una temporalidad si se cumple **todo** (vista principal, los tres tercios, todas las celdas juntas):
1. Media bruta > 0.
2. Media neta > 0.
3. Media con coste doble > 0.
4. Mejor que la **gemela al azar** en el percentil ≥ 95. Gemela: mismo minuto de entrada, mismas distancias de SL y de los tres TP desde el cierre, dirección al azar. 1.000 sorteos, semilla **20261219**.
5. Mejor que **"sin puntos"** en ≥ +0,03 R. "Sin puntos" = misma regla con mínimo de puntos 0: solo gatillo + TP3 ≥ 2R + una a la vez.

**Diagnóstico:**
- Gemela con media bruta claramente ≠ 0 (|t| > 3) → CÓDIGO o DATOS.
- Bruta ≤ 0 → MERCADO.
- Bruta > 0 y neta ≤ 0 → MERCADO + COSTE. Se informa el coste medio en R por mercado.
- "Con puntos" ≈ "sin puntos" → los puntos no aportan.

Se informan también, sin decidir: medias por nivel de puntos (3, 4, 5) y las dos vistas secundarias.

### E3 · Walk-forward anclado (VALIDAR, 2019 → 2022)
- Antes de cada año Y, con todo lo anterior (2010 → Y−1): una celda está **encendida** si su media neta (vista principal) es > 0. Si no, sus operaciones de ese año van "en sombra" y no cuentan.
- No hay perillas que ajustar: solo se decide encender o apagar.
- **Pasa una temporalidad si se cumple todo:**
  1. Media neta > 0 juntando los 4 años, con p unilateral (error agrupado por semana) que pase **Holm** sobre las 3 temporalidades (primer listón 0,05/3).
  2. ≥ 3 de 4 años con media neta > 0.
  3. Media > 0 con coste doble.
  4. Media > 0 sin las 5 mejores operaciones.
  5. ≥ 60 % de los mercados con ≥ 10 operaciones son positivos, y ningún mercado aporta más del 40 % de la ganancia.
  6. Gana a la gemela al azar (percentil ≥ 99) y a "sin puntos" (≥ +0,03 R).
- **Celdas sueltas** (mercado × temporalidad, 78 en total): solo se puede afirmar que "funciona en X" si su p pasa **Holm sobre las 78 celdas**.

### E4 · Monte Carlo con la cuenta de 10 $ (operaciones de VALIDAR)
- **Métodos:** 10.000 reordenaciones y 10.000 bootstrap estacionario por semanas (bloque medio de 4 semanas). Horizonte: un año medio de VALIDAR.
- **Libro 10 $ (principal):**
  - Una posición abierta a la vez en todos los mercados (con 5 $ de tope no caben dos). Empates: el orden de la lista de mercados.
  - Lote **0,03** (para cerrar por tercios).
  - "**No cabe**" (no se toma y se cuenta) si con 0,03 el riesgo pasa de 5 $ o del 50 % del saldo.
- **Libro 10 $ (secundario):** lote 0,01 con "todo en TP1" y "todo en TP3".
- **Pasa si:** P(saldo ≤ 5 $) ≤ 10 %, P(saldo ≤ 1 $ o sin saldo para la operación más pequeña) ≤ 2 % y la mediana del saldo final es > 10 $.
- **Además, una cuenta teórica al 1 % de riesgo** (sin lote mínimo), para separar "la regla no aguanta" de "la cuenta es pequeña".

### E5 · Examen 2023 → nov-2026 (una sola vez)
- Solo entran las temporalidades que pasaron E1-E4. Si ninguna pasó, **el examen no se abre**.
- **Pasa si:** los mismos 6 puntos de E3 en el examen **y** Sharpe deflactado ≥ 0,95 (Bailey y López de Prado, 2014).
  - N de pruebas = **243** = (78 celdas + 3 temporalidades) × 3 vistas de puntuación, aunque solo la principal decida.
  - Cada error de código que obligue a repetir suma 1.
- Si pasa → **solo papel/demo en silencio**, con su propio registro. Nunca dinero real directamente.

## 7 · Lo que NO se hará (compromiso)

- **No se añade ningún filtro después de ver números:** ni horario, ni mercados elegidos a dedo, ni otro mínimo de puntos, ni otro TP, ni mover el SL a break-even.
- Cualquier cambio así es **otra hipótesis**, con su propio prerregistro, que suma pruebas.
- Las condiciones de la dueña (paso 4c: horario, mercados y temporalidades donde la idea tiene sentido) se fijan **antes de E1**. Si no dice nada, se mide todo lo de §3.
- No se rescata nada que suspenda el examen.

## 8 · Mi apuesta (antes de medir)

- **E1:** pasan las tres temporalidades (hay ~62.000 señales en 15m, ~16.800 en 1H y ~4.900 en 4H en DECIDIR).
- **15m:** bruto ≈ 0 y neto negativo; muere en **E2 por coste**. El riesgo medio es pequeño frente a 1,2-3 pips de spread.
- **1H y 4H:** bruto entre −0,05 y +0,05 R; "con puntos" ≈ "sin puntos" (diferencia < 0,03 R); mueren en **E2**.
- Los TP lejanos (más de 5 R, rellenos con R o con liquidez vieja) se tocarán poco. El resultado por tercios saldrá dominado por el SL y el TP1.
- **Probabilidad de que alguna temporalidad pase el examen: ≤ 5 %.**
- Si me equivoco, mejor: se apunta en LECCIONES.md.

## 9 · Preguntas abiertas para la dueña (antes de E1)

1. **Tercios y lote mínimo:** con 0,01 lote no se puede cerrar por tercios. ¿Mides "tres tercios" con 0,03 lote (y aceptas que muchas operaciones "no quepan" en 10 $), o prefieres una sola salida (todo en TP1, o todo en TP3)? Propuesta: tercios como vista principal en R; en la cuenta de 10 $, las dos versiones.
2. **Volumen:** en tu TradingView (Vantage) el forex tiene volumen de ticks, y el Pine lo usa para el desplazamiento de los FVG. Aquí no lo tenemos, así que el filtro no actúa en forex. ¿Lo aceptas como diferencia declarada?
3. **Horario de las velas:** ¿en tu gráfico las velas de 4H y del día empiezan a las 22:00 UTC (servidor de Vantage) o a otra hora? Cambia qué velas ve el indicador.
4. **SL más allá del TP1 (break-even):** el Pine no mueve el SL al tocar TP1. ¿Lo dejamos así (fiel al Pine)? Moverlo sería otra hipótesis.
5. **TP muy lejanos:** hay señales con TP3 a 10-18 R (liquidez vieja; ver los casos 1 y 6). ¿Así lo quieres, o es algo que el Pine debería limitar? (No se cambia para esta medición.)
6. **Viernes y rollover:** las señales del cierre del viernes no tienen precio hasta el domingo y se descartan; las de las 22:00 se retrasan a las 23:00. ¿De acuerdo?
7. **Paso 4c:** ¿en qué horario, mercados y temporalidades tiene sentido para ti? Por defecto: todo.

## 10 · Antes de medir hace falta
1. Que la dueña diga "estas son mis reglas" y responda §9.
2. **Revisión visual 4b:** los 10 casos `investigacion/confluencia_v7/casos_v7_1.png` … `_10.png`.
   - Sorteo: semilla 20261219; orden de temporalidades [15m, 1H, 4H, 15m, 1H, 4H, 15m, 1H, 4H, 1H]; un mercado distinto en cada caso; solo señales operables de DECIDIR.
   - Hacen falta **≥ 7 de 10 "sí"**. Si no, primero se corrige la regla (y eso cambia la hipótesis).
3. Spreads y valor de 0,01 lote revisados en el MT5 de Vantage.
4. sha256 del Pine (`b4288f14…`), del código y de este archivo, apuntados en REGISTRO.md antes de abrir VALIDAR.

---

# v7.1 · Los 8 filtros de los libros (Aronson, 20-dic-2026)

**Borrador para que la dueña lo apruebe.** El texto de v7.0 de arriba se mantiene tal cual; esta sección lo amplía. v7.1 es **otra hipótesis** (§7: un cambio de regla lleva su propio prerregistro y suma pruebas).

## A · Por qué existe v7.1
- La revisión visual 4b de v7.0 (`confluencia_v7/revision_libros_douglas.md`, según principios de Brooks, Wyckoff, Tharp, M. Douglas, Elder, Murphy, Nison, ICT) dio **4 "sí" de 10** (3 dudo, 3 no): no llega a 7/10, así que v7.0 **no se mide** y primero se corrige la regla.
- Patrones vistos: 0 de 10 con barrido; 5 de 10 con TP inventados (R) o a más de 6 R; el spread pesa en 15m; entradas tras velas fuertes en contra, en mitad del rango, en hora asiática o el viernes tarde.
- **Los 8 cambios se decidieron ANTES de ver ningún número** (ningún R, ningún % de aciertos, ninguna vela posterior a una entrada de v7.1). Lo único que se ha mirado después son **recuentos de señales** (abajo, §D).

## B · Las reglas v7.1 (todas obligatorias para dar señal)
La especificación es `tradingview/mapa_institucional_senales.pine` **v7.1** (sha256 `e934912b…c3f837`, grupo "05 - FILTROS v7.1"). Es v7.0 en modo Confluencia **más**:
1. **Barrido obligatorio:** BUY solo si hubo un barrido alcista (SSL tomada y cierre de vuelta por encima) en las últimas 20 velas, incluida la de la señal. SELL simétrico con BSL. Los puntos siguen contándose 0-5 (incluido este) y el mínimo sigue en 3.
2. **Escalera de TP:** candidatos = zonas de liquidez vivas a favor a **entre 0,8 R y 5 R**. Hace falta **al menos 1** (TP1 siempre es liquidez real); si no, no hay señal. De la más cercana a la más lejana: TP1 = cand[0]; TP2 = cand[1] o, si no hay, mín(TP1 + 1 R; entrada + 5 R); TP3 = cand[2] o mín(TP2 + 1 R; entrada + 5 R) (en la dirección de la operación). Etiqueta "LIQ" o "R". Sigue exigiéndose TP3 ≥ 2 R.
3. **Vela de la señal:** BUY si cierre ≥ mínimo + ⅔ × (máximo − mínimo); SELL si cierre ≤ máximo − ⅔ × (máximo − mínimo). Vela sin rango → no.
4. **Premium/descuento:** mitad = (máximo de 50 velas + mínimo de 50 velas) / 2, incluida la de la señal. BUY solo si cierre ≤ mitad; SELL solo si cierre ≥ mitad.
5. **No entrar tras 2 velas fuertes en contra:** BUY bloqueada si las velas [1] y [2] son las dos bajistas con cuerpo ≥ 0,8 × ATR14 (ATR de la vela de la señal). SELL simétrico.
6. **Riesgo ≥ 8 spreads:** en Python, el spread de Vantage de §5 para ese mercado. **Diferencia declarada:** en el Pine es el input "Spread típico" (en precio), que por defecto vale 0 = filtro apagado; la dueña tendría que poner su spread para ver en pantalla lo mismo que se mide.
7. **Viernes:** no hay señal nueva si la vela **cierra** en viernes a las 16:00 UTC o más tarde.
8. **Killzones:** la hora de **cierre** de la vela (UTC) tiene que estar en (07:00, 10:00] o (12:00, 15:00]. En 4H (velas cortadas a las 22 UTC) solo valen las que cierran a las 10:00 y a las 14:00.

Todo lo demás de §2-§5 (SL, una operación a la vez, ejecución en 1m, costes, tramos, candado) no cambia. El código: `confluencia_v7/codigo/v7.py` con `{"v71": True}` (port A) y `v7_b.py` con `v71=True` (port B).

## C · E0 v7.1 — HECHO, PASA (`confluencia_v7/log_e0.md`, sección v7.1)
- Port A = port B en EURUSD 1H 2011-2013 (14 = 14), GBPJPY 15m 2011-2013 (26 = 26) y BTCUSDT 4H (1 = 1). v7.0 sigue idéntico.
- Truncado 10/10 (semilla 20261220).
- Primera y última señal de EURUSD 1H comprobadas a mano en los 8 filtros (sin mirar el resultado).

## D · Recuentos ya vistos (solo nº de señales, DECIDIR)
- v7.1 deja **1.756 señales en 15m, 550 en 1H y 284 en 4H** (v7.0: 62.264 / 16.768 / 4.859). Tabla: `confluencia_v7/conteo_senales_decidir_v71.csv`. Embudo filtro a filtro en `log_e0.md`.
- **Aviso que hay que resolver ANTES de E1:** el listón de E1 de v7.0 (≥ 300 operaciones y ≥ 12 pares con ≥ 30 cada uno) se escribió para v7.0. Con v7.1, en 1H solo 5 pares llegan a 30 y en 4H ninguno. Si se deja así, 1H y 4H mueren en E1 por falta de muestra. Cambiarlo ahora es legítimo (solo se han visto recuentos, no resultados), pero tiene que decidirlo la dueña y quedar escrito antes de E1. Propuesta del equipo: para v7.1, E1 pasa una celda/grupo con **≥ 300 operaciones en total**; las celdas de un solo mercado se informan sin decidir.

## E · Revisión visual 4b de v7.1
- 10 casos NUEVOS: `confluencia_v7/casos_v71_1.png` … `casos_v71_10.png` (código `codigo/casos_v71.py`).
- Sorteo: semilla **20261221**; orden de temporalidades [1H, 15m, 1H, 4H, 1H, 15m, 1H, 4H, 1H, 1H]; un mercado distinto en cada caso; solo señales v7.1 de DECIDIR con entrada operable.
- Cortados en la vela de la entrada (no se ve el después). El cuadro muestra los 5 puntos y los 8 filtros ✔, y se dibuja la mitad del rango de 50 velas.
- Hace falta **≥ 7 de 10 "sí"** antes de medir.

## F · Respuestas propuestas por el equipo a las preguntas de §9 — **pendiente de confirmación de la dueña**
1. **Tercios y lote mínimo:** la **vista decisiva en dinero es 0,01 lote con una sola salida** (todo en un TP, sin partir). Los **tercios se informan en R** (no deciden en $). *(Falta que la dueña diga en qué TP sale la salida única; propuesta: TP1, que siempre es liquidez real en v7.1.)* — pendiente de confirmación de la dueña.
2. **Volumen:** se acepta la diferencia (en forex de HistData no hay volumen y el filtro de volumen del FVG no actúa). — pendiente de confirmación de la dueña.
3. **SL:** **no se mueve** al tocar TP1 (fiel al Pine). — pendiente de confirmación de la dueña.
4. **Viernes y rollover:** se descartan las señales del viernes sin precio y se retrasan a las 23:00 las del rollover (con v7.1 casi no quedan: filtros 7 y 8). — pendiente de confirmación de la dueña.
5. **Foco (paso 4c):** **1H, mayores + cruces, sin los exóticos USDMXN, USDZAR, USDNOK y USDSEK, en Londres/NY** (las killzones ya lo imponen). **Se miden todas las celdas**, pero la celda **principal declarada de antemano** es ese foco (479 señales en DECIDIR; 486 si entra USDSGD — **duda: USDSGD no está en la lista de exóticos a quitar; propuesta: fuera, por ser exótico**). Las demás celdas solo se informan. — pendiente de confirmación de la dueña.
6. **Pruebas:** la celda principal es la que decide; las otras cuentan para el N del Sharpe deflactado de E5 (v7.1 suma sus propias pruebas a las de v7.0).

## G · Mi apuesta para v7.1 (antes de medir)
- Menos señales y más "limpias" a la vista, pero la pregunta sigue siendo la misma: neto > 0 R tras el spread y mejor que la gemela al azar.
- Probabilidad de que la celda principal pase el examen: **≤ 10 %**. Riesgo principal: poca muestra (≈ 50 señales/año en el foco 1H), que hace casi imposible distinguir una ventaja pequeña del azar.
