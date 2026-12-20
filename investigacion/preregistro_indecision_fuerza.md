# Preregistro: "indecisión, fuerza y continuidad" (Prado, 19-dic-2026)

Escrito ANTES de tocar datos para esta pregunta. Nadie del equipo ha buscado todavía ninguna vela de indecisión ni de fuerza, ni ha mirado ningún resultado.
Este documento no cambia el bot y no se hace commit.

## 0 · Qué pide la dueña, qué se enseña y de dónde venimos

**Lo que pide la dueña:** "Indecisión fuerza y continuidad". Es una enseñanza común de *price action* en español: una vela de indecisión, después una vela de fuerza que rompe hacia un lado, y el precio **continúa** hacia ese lado.

**Qué dicen las fuentes (búsqueda del 19-dic-2026; casi todo son blogs de brókers e ideas de TradingView, ninguna trae estadísticas):**
- **Indecisión** = cuerpo pequeño con mechas a los dos lados: doji, peonza (*spinning top*) y vela de onda alta ([TradingView, "Indecisión en el gráfico"](https://es.tradingview.com/chart/BTCUSDT/UhDOWrre/); [Finantres, peonza](https://finantres.mx/vela-peonza/); [Pepperstone](https://pepperstone.com/es-la/aprender-a-operar/guias-de-trading/graficos-de-velas)). Por sí sola **no es entrada**: "esperar confirmación" ([HMarkets](https://hmarkets.com/es/blog/12-patrones-de-velas)).
- **Fuerza** = no hay término estándar; en la práctica es una vela de cuerpo grande y mechas cortas (marubozu / *big white*): "cuanto más largo el cuerpo, mayor la fuerza" ([NAGA](https://naga.com/en/lat/academy/patrones-de-velas-japonesas); [Rankia](https://www.rankia.cl/blog/analisis-ipsa/3320503-velas-japonesas-tipos-interpretacion-patrones-cambio-tendencia?page=1); [EBC, cuerpo e impulso](https://www.ebc.com/es/forex/271493.html)). La versión con números más concreta que se encontró: la "estrategia sin mecha" de FTMO, mecha del lado del movimiento **< 10 % del rango** y SL bajo el mínimo de la vela ([FTMO](https://ftmo.com/es/blog/la-estrategia-sin-mecha-como-leer-el-impulso-del-mercado-sin-un-solo-indicador/)).
- **El disparador** más citado es la **ruptura del máximo (o mínimo) de la vela de indecisión**; la versión prudente entra al **cierre** de la vela que rompe ([Finantres](https://finantres.mx/vela-peonza/); [HMarkets](https://hmarkets.com/es/blog/12-patrones-de-velas)); otra pone una orden stop unos pips por encima del máximo ([FXNX](https://fxnx.com/es/blog/desbloquea-los-patrones-de-velas-mas-fuertes)).
- **SL** más citado: al otro lado de la vela de indecisión o de la de ruptura ([HMarkets](https://hmarkets.com/es/blog/12-patrones-de-velas)); otros, en el soporte/resistencia más cercano ([Novatos Trading Club](https://www.novatostradingclub.com/blog/la-manera-correcta-operar-esta-vela-japonesa-trading/)).
- **Continuidad** = el patrón dice que "la fuerza dominante persiste" ([EBC, continuación](https://www.ebc.com/es/forex/263851.html)); LiteFinance dice que funciona mejor en H1, H4 y D1 ([LiteFinance](https://www.litefinance.org/es/blog/for-beginners/como-leer-los-graficos-de-velas/velas-de-continuacion-de-tendencia/)).
- **Variantes** que se ven: (a) entrar al cierre de la fuerza; (b) esperar un **retroceso** dentro de la vela de fuerza; (c) añadir contexto (soporte/resistencia, tendencia, medias de 50/200, volumen). Las de (c) NO se prueban aquí (cada filtro sería un dardo más; ver §8).
- **Límite de la búsqueda:** no se encontró un vídeo de YouTube concreto con reglas numéricas; `es.tradingview.com` no se pudo abrir desde esta sesión (red), así que lo de TradingView viene del resumen del buscador. Ninguna fuente da números de cuerpo para la "indecisión" ni de tamaño para la "fuerza": los umbrales de §3 son nuestros, redondos, elegidos hoy sin mirar datos.

**Memoria (Graham):** en `REGISTRO.md` no hay ningún estudio de "indecisión → fuerza". Lo más cercano:
- Rachas de velas del mismo color (lección 31): tras 3-4 velas iguales hay un pelín MÁS de giro (+0,5 a +1,2 pt), no continuidad; operarlo pierde en todo por el spread.
- Tres regímenes (lección 32): incluso en 4H el coste se come una ventaja bruta de +0,05 R; con 10 $ el lote 0,01 en 4H forex arriesga 3-4 $.
- `estudio_insidebar.py` (inside bar / NR7 diario con órdenes OCO, antiguo, Yahoo 1H) es parecido en espíritu (vela pequeña → ruptura) pero en diario y sin preregistro; su resultado no está en REGISTRO. No se repite: aquí la vela pequeña se define por el **cuerpo**, no por quedar dentro de la madre, y el gatillo es el **cierre** de una vela grande.

**Lecciones que pesan aquí:** 1 (no perseguir: entrar al cierre de una vela grande es entrar tarde) · 3 (las capturas se eligen después) · 5 y 31 (en 5m el spread manda) · 6 y 32 (la cuenta de 10 $ no aguanta stops de 4H) · 29 (algo "demasiado bueno" es un fallo de datos).

**Riesgo principal (específico de esta idea):** la vela de fuerza es grande por definición, así que el SL (al otro lado de las dos velas) es grande y la entrada al cierre llega tarde (lección 1). Y una vela grande en 5m suele ser una noticia: el "patrón" puede ser solo "hubo noticia". Por eso el control decisivo es **la misma vela de fuerza SIN indecisión antes**: si da lo mismo, la indecisión no aporta nada.

---

## 1 · Datos (lista cerrada)
| Grupo | Mercados | Fuente | ¿Entra? |
|---|---|---|---|
| Forex mayores (7) | EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD | HistData 1m (bid), `scratchpad/camino/trabajo/m1/*.npz` | Sí, 2010 → 13-nov-2026 |
| Forex cruces (12) | EURGBP, EURJPY, EURCHF, EURAUD, EURCAD, GBPJPY, GBPCHF, GBPAUD, AUDJPY, AUDNZD, CADJPY, NZDJPY | igual | Sí |
| Forex exóticos (5) | USDMXN, USDZAR, USDNOK, USDSEK, USDSGD | igual | Sí |
| Cripto (2) | BTCUSDT, ETHUSDT spot | data.binance.vision 1m (último trade), `scratchpad/camino/datos/binance` (y su copia en `m1/`) | Sí, ago-2017 → 30-nov-2026 |
| Oro, índices | XAUUSD, SPX, NSX | — | **FUERA** (años incompletos; no se meten a medias) |

- **Antes de medir**, el script lista qué archivo usa por par y año; si falta un par-año, se dice y queda fuera (no se rellena).
- **Corte diario** 22:00 UTC. **Limpieza** igual que en `preregistro_velas_seguidas.md` §1: picos de 1m (> 1 ATR diario del cierre anterior y del siguiente) → se excluye toda señal cuyas velas I, F o la operación contengan un pico; día de forex con > 20 % de minutos faltantes entre 07 y 17 UTC → fuera. Se informa cuántas se pierden por motivo.
- **Precios:** forex con el bid y los costes aparte; cripto con el último trade (se avisa en cada tabla).

## 2 · Temporalidades y velas
- **5m, 15m y 1H** (principales) y **4H** (solo REFERENCIA: se mide y se cuenta como prueba, pero la lección 32 ya dice que con 10 $ no cabe).
- Construidas desde 1m, alineadas al reloj UTC (5m: :00, :05…; 15m: :00, :15…; 1H: en punto; 4H: 22, 02, 06, 10, 14, 18 UTC).
- **Vela completa:** ≥ 80 % de sus minutos (5m ≥ 4; 15m ≥ 12; 1H ≥ 48; 4H ≥ 192). Una incompleta es un **hueco**.
- **Las velas I y F tienen que ser consecutivas** y sin hueco entre ellas (ni fin de semana).
- **ATR14** de Wilder de esa temporalidad, con velas cerradas **hasta la vela I incluida** (la F no entra en su propio listón).

## 3 · El patrón exacto (fijado ahora; ÚNICA definición)
Notación de una vela: rango = H − L; cuerpo = |C − O|; mecha superior = H − max(O, C); mecha inferior = min(O, C) − L.

**Vela de INDECISIÓN (I)** — doji / peonza:
1. cuerpo ≤ **25 %** del rango;
2. mecha superior ≥ **20 %** del rango **y** mecha inferior ≥ **20 %** del rango (mechas a los dos lados; quita martillos y estrellas fugaces);
3. rango ≥ **0,3 × ATR14** (quita las velas "muertas" de madrugada, que no son indecisión sino falta de mercado);
4. rango ≤ **1,5 × ATR14** (quita las velas de onda alta de una noticia; la indecisión es una pausa).

**Vela de FUERZA (F)** — la vela inmediatamente siguiente a I:
1. cuerpo ≥ **60 %** del rango de F;
2. cuerpo ≥ **1,0 × ATR14**;
3. mecha del lado del movimiento ≤ **20 %** del rango (alcista: H − C ≤ 0,2 × rango; bajista: C − L ≤ 0,2 × rango);
4. **cierre más allá del rango de I:** alcista C(F) > H(I); bajista C(F) < L(I).

**Dirección:** la del color de F (verde → compra; roja → venta). Una F que cumple 1-3 pero no cierra fuera del rango de I no es señal.

**Horario:** no se abre nada entre 21:00 y 23:59 UTC (rollover). En 5m, 15m y 1H toda posición se cierra a la fuerza a las **20:55 UTC** (intradía, sin swap). En 4H rige lo de `preregistro_tres_regimenes.md` §2 (cierre viernes 20:55; cada 21:00 cruzada = 1 spread más; sin entradas en sábado/domingo).

**Una posición por mercado, temporalidad y variante.** Si llega una señal con una abierta, se ignora (se cuenta).

## 4 · Las dos preguntas

### P1 · Descriptiva: ¿después de I + F el precio continúa más?
- **Medida principal (continuidad):** C1 = dirección × (cierre de F+1 − cierre de F) / ATR14. Es decir, cuánto avanza a favor la vela siguiente, en ATR.
- **Medidas secundarias (se informan, no aprueban nada):** P(F+1 del mismo color que F); C3 = lo mismo hasta el cierre de F+3.
- **Comparaciones (por mercado, temporalidad y bloque):**
  1. **Control "fuerza SIN indecisión":** velas que cumplen EXACTAMENTE las 4 condiciones de F respecto a su vela previa (incluido cerrar fuera del rango de la previa), pero cuya vela previa **no** cumple la definición de I. Mide si la indecisión aporta algo.
  2. **Base incondicional:** todas las velas no doji (cuerpo > 0) con la siguiente sin hueco; C1 firmado con su propio color. Mismo horario.
  3. **Momentos al azar:** 1.000 sorteos (semilla **20261219**) de cierres al azar del mismo mercado, temporalidad, año y bloque horario (00-07, 07-12, 12-17, 17-21 UTC). Debe dar lo mismo que la base 2 (diferencia < 0,005 ATR); si no, hay un fallo de código y no se sigue.
- **Efectos:** ΔA = C1(I+F) − C1(control sin indecisión); ΔB = C1(I+F) − C1(base).
- **Error estándar** agrupado por día de mercado (corte 22 UTC), todos los mercados del día en el mismo grupo.
- **Familia P1:** 2 efectos × 4 temporalidades = **8 pruebas**. Umbral p unilateral < 0,05 / 8.

### P2 · Operable: comprar/vender a favor de F, con costes reales
Cuatro variantes por temporalidad (2 entradas × 2 objetivos), fijadas ahora:

| Variante | Entrada | SL | TP | Salida por tiempo |
|---|---|---|---|---|
| **C-1R** | a mercado, apertura de la vela siguiente a F | extremo del patrón: compra → mín(L(I), L(F)); venta → máx(H(I), H(F)) | 1 R | cierre de la 12.ª vela tras la entrada |
| **C-2R** | igual | igual | 2 R | igual |
| **R-1R** (retroceso) | orden LIMITADA al 50 % del cuerpo de F, válida durante las 3 velas siguientes; si no se llena, no hay operación (se cuenta) | igual | 1 R | 12 velas desde el llenado |
| **R-2R** | igual | igual | 2 R | igual |

- **R** = distancia entrada → SL (en precio de ejecución). TP fijado al entrar.
- **Orden limitada:** compra llena si el **ask** ≤ nivel; venta si el **bid** ≥ nivel. Sin deslizamiento en la entrada. Si en el mismo minuto se toca el nivel y el SL, cuenta como SL. Aviso: el llenado de limitadas en velas de 1m es optimista; se dice en cada tabla.
- **No se descarta ninguna señal por tener R pequeña.** Solo si la entrada queda ya más allá del SL (hueco) — se cuenta.
- **Ejecución:** el motor validado `investigacion/tres_regimenes/codigo/motor.py` (compras en ask, ventas en bid; SL/TP minuto a minuto con 1m; SL y TP en el mismo minuto → SL; hueco en SL → apertura del minuto). Lo nuevo (detector de I/F y orden limitada) pasa su propia prueba de humo (§9) antes de E1.
- **Familia P2:** 4 variantes × 4 temporalidades = **16 combinaciones**. Holm-Bonferroni sobre 16 (primer listón 0,05/16 = 0,0031).

### Controles de P2 (para cada combinación)
1. **Misma vela de fuerza SIN indecisión previa:** las mismas 4 variantes sobre el control de P1 (SL en el extremo de la vela previa y F). Si I+F no le gana en ≥ **+0,03 R**, la indecisión no aporta.
2. **Gemela al azar:** mismo mercado, mismo minuto de entrada, misma distancia de SL y TP (en R), misma salida por tiempo, dirección a cara o cruz; 1.000 sorteos, semilla 20261219.

## 5 · Costes y tamaño (los de `preregistro_tres_regimenes.md`)
- **Spread:** EURUSD 1,2 pips; GBPUSD y USDJPY 1,5; AUDUSD, NZDUSD, USDCAD, USDCHF 1,8; cruces sin JPY 2,5; con JPY 3,0; USDSGD 4; USDNOK y USDSEK 30; USDMXN 60; USDZAR 100; BTC 20 $; ETH 2 $.
- **Deslizamiento:** 0,2 pips por lado en mayores, 0,5 en el resto del forex, 0,02 % en cripto; **el doble en las salidas por SL**; 0 en la entrada limitada. 4H: 1 spread más por noche.
- **Coste doble:** todo × 2 (obligatorio informarlo). Se informa el coste medio y mediano en R por mercado y temporalidad, y qué % de operaciones paga > 0,3 R de coste.
- **Spreads y valor de 0,01 lote** a revisar en MT5 de Vantage antes de medir; si MT5 da más, se usa el mayor. Si no se puede, se marca SIN CONFIRMAR.
- **Tamaño:** riesgo objetivo **0,50 $**; lote = mayor múltiplo de 0,01 que no pase 0,50 $, mínimo 0,01. **"No cabe"** si con 0,01 el riesgo pasa de 5 $ o del 50 % del saldo; **"sobre-riesgo"** si está entre 0,50 y 5 $. Dos libros: **libro R** (todas las señales) y **libro 10 $** (saldo inicial 10 $, una posición a la vez en todos los mercados, cada variante con su propio libro).

## 6 · Partición
| Bloque | Fechas | Uso |
|---|---|---|
| DECIDIR | 2010-01-01 → 2018-12-21 (cripto desde sep-2017, tras calentar el ATR) | E1, E2 |
| VALIDAR (walk-forward anclado) | 2019, 2020, 2021, 2022 (hasta 21-dic) | E3, E4 |
| EXAMEN | 2023-01-02 → 13-nov-2026 forex / 30-nov-2026 cripto | E5, **una sola vez** |

- **Embargo:** fuera las señales entre el 22-dic y el 1-ene de cada frontera.
- **Uso previo, declarado:** 2023-2026 está **intacto para este patrón** (tres regímenes no abrió su examen), pero el equipo ya miró ese mercado para el camino de la liquidez, las rachas de color y otras preguntas. Cuenta como "visto para otras preguntas", no como datos nuevos.
- **Congelado:** sha256 de este archivo y del código en REGISTRO.md antes de abrir VALIDAR, y otra vez (con la lista de supervivientes) antes del EXAMEN.

## 7 · El embudo (hoja de recuento obligatoria, una fila por combinación, aunque todo sea 0)
| Combinación | E0 humo | E1 trades | E2 coste | E3 walk-forward | E4 Monte Carlo | E5 examen | Dónde murió | ¿Datos, código o mercado? |
|---|---|---|---|---|---|---|---|---|

- **E0 (motor):** ya superado (`investigacion/prueba_humo/`, 198/198; tres regímenes 9/9 a mano). Para este patrón solo falta la humo del detector (§9).
- **E1 · Trades mínimos (DECIDIR):** ≥ 300 operaciones (y el control sin indecisión ≥ 100) en ≥ 12 de los 26 mercados con ≥ 5 cada uno. 0 o casi 0 → CÓDIGO. Muchas perdidas por huecos/picos → DATOS.
- **E2 · Coste real (DECIDIR), todas:** media bruta > 0; media neta > 0; neta con coste doble > 0; I+F ≥ control sin indecisión + 0,03 R; p unilateral (agrupado por día) < 0,05/16. Bruta ≤ 0 → MERCADO. Bruta > 0 y neta ≤ 0 → MERCADO + COSTE. Gemela al azar con |t| > 3 en bruto → CÓDIGO o DATOS.
- **E3 · Walk-forward (VALIDAR):** antes de cada año, la combinación está encendida si su neta acumulada (2010 → año anterior) es > 0. Pasa si: neta > 0 en los 4 años juntos con p < listón de Holm sobre los supervivientes de E2; ≥ 3 de 4 años positivos; > 0 con coste doble; > 0 sin las 5 mejores; ≥ 60 % de los mercados con ≥ 10 operaciones positivos y ninguno > 40 % de la ganancia; por encima del p99 de la gemela al azar; ≥ control sin indecisión + 0,03 R.
- **E4 · Monte Carlo (operaciones de VALIDAR):** 10.000 barajados y 10.000 bootstrap estacionario por semanas (bloque medio 4). Pasa si en el libro 10 $: P(saldo ≤ 5 $) ≤ 10 %, P(quiebra) ≤ 2 %, mediana final > 10 $. También cuenta teórica al 1 % (para separar regla de tamaño de cuenta).
- **E5 · Examen (una vez):** solo entran como mucho **4 combinaciones** (las de mayor z en VALIDAR; orden fijado ahora). Mismos puntos de E3 en 2023-2026 **y** Sharpe deflactado (Bailey y López de Prado) ≥ 0,95 con el N de §8. Si ninguna llega, el examen **no se abre** y queda intacto.
- **Si pasa:** solo papel/demo en silencio. Nunca dinero real directamente.

## 8 · Número de pruebas (máximo fijado ahora) y relajaciones
- **Pruebas contadas desde ya, se midan o no:** 8 (P1) + 16 (P2) + 16 (P2 control sin indecisión) = **40**.
- **Relajaciones (solo si una temporalidad muere en E1 por falta de operaciones; una a la vez, nunca juntas, nunca tras ver el examen):**
  - **RL1:** indecisión con cuerpo ≤ 35 % (en vez de 25 %).
  - **RL2:** fuerza con cuerpo ≥ 0,7 × ATR14 (en vez de 1,0).
  - Cada relajación medida suma sus 4 variantes por temporalidad (y su control). **Techo absoluto: N = 72.** No hay más variantes, ni otros umbrales, ni filtros de contexto.
- **Un error de código** que obliga a repetir: se corrige, se apunta con fecha y motivo, se repite TODO desde DECIDIR y suma 1 prueba.
- Sharpe deflactado con el N real alcanzado (40 si no se relaja nada).

## 9 · Controles antes de medir
- **Humo del detector:** para cada temporalidad, el log da nº de señales, primera y última (fecha, O/H/L/C de I y F, ATR, entrada, SL, TP, salida y coste). Se reconstruyen a mano desde la 1m **3 señales por temporalidad** (primera, última, una al azar) y **2 llenados de orden limitada**. Tienen que coincidir al pip. Si no → CÓDIGO, no se pasa a E1.
- **Mirada al futuro:** 1.000 señales al azar (semilla 20261219) recalculadas con los datos CORTADOS al cierre de F: la etiqueta I, la etiqueta F, el ATR, la entrada, el SL y el TP tienen que coincidir 1.000/1.000.
- **Velas agregadas:** 200 velas al azar por temporalidad contra una agregación hecha con otro código.
- **Base = momentos al azar** (P1).
- **Revisión visual (paso 4b de EQUIPO.md):** Aronson dibuja 10 señales I+F al azar de DECIDIR (mezclando temporalidades, sin decir si ganaron) y 5 del control sin indecisión. La dueña marca sí / no / dudo. Si menos de 7 de 10 son "sí, eso es indecisión y fuerza", no se mide: se corrige la regla y se escribe aquí antes.
- **Presupuesto:** 26 mercados × 4 temporalidades; un mercado cada vez, 4 en paralelo; si pasa de 6 h de máquina, se para y se informa.

## 10 · Prohibido (sin excepciones)
- **Martingala / "gale"**, **promediar** a la contra, "recovery", cubrir sin SL, o volver a entrar tras un SL en el mismo patrón.
- **Rescatar después de ver un resultado:** añadir soporte/resistencia, medias 50/200, volumen, "solo Londres", "solo EURUSD", otro cuerpo u otro ATR, quitar mercados o años. Cualquier idea nueva va a un preregistro NUEVO.
- Abrir el EXAMEN más de una vez o mirar un trozo antes.
- Cambiar definiciones o costes después de ver DECIDIR.
- Presentar como hallazgo un gráfico bonito de un I+F que salió bien.

## 11 · La apuesta de Prado (escrita antes, para calificarla después)
- **P1:**
  - Tras una vela de fuerza, la siguiente vela **apenas continúa**: C1 entre −0,02 y +0,02 ATR en forex 5m/15m (en corto plazo hay un pelín de giro, lección 31), algo positivo en cripto (+0,01 a +0,04).
  - **La indecisión previa no añade nada:** |ΔA| < 0,02 ATR en las 4 temporalidades. Ninguna pasa el listón de P1 con ΔA.
- **P2:**
  - Bruto entre −0,05 y +0,03 R en todas.
  - Coste medio: 5m 0,3-0,6 R; 15m 0,15-0,3 R; 1H 0,07-0,15 R; 4H 0,03-0,06 R (forex mayores; más en cruces y exóticos).
  - La entrada en **retroceso** saldrá algo mejor en bruto por operación, pero con muchas señales sin llenar y las que se escapan sin cobrar (selección adversa): no salva el coste.
  - **Todas mueren en E2** (5m y 15m por coste; 1H y 4H por falta de ventaja bruta). El examen no se abre. Probabilidad de que alguna pase E5: **≤ 3 %**.
  - **Libro 10 $:** en 1H forex casi todo será "sobre-riesgo" (1-2 $ con 0,01) y en 4H muchas "no cabe" (lección 32).
- Si me equivoco, mejor: se apunta en LECCIONES.md.

---

## Qué cuenta como encontrar algo (para la dueña, en simple)
- **La regla, tal cual la entendimos:** una vela pequeña con mechas a los dos lados (**indecisión**), justo después una vela grande, con poca mecha, que cierra por encima del máximo (o por debajo del mínimo) de la pequeña (**fuerza**). Se entra a favor de la fuerza: al abrir la siguiente vela o esperando que el precio vuelva a la mitad de la vela grande. Stop al otro lado de las dos velas. Objetivo 1R o 2R, o se sale a las 12 velas.
- **Qué vamos a mirar:** todas las veces desde 2010 en 5m, 15m y 1H (y 4H como referencia), en 24 pares de forex, BTC y ETH. Sin filtros de contexto: primero hay que saber si el patrón solo vale algo.
- **Primera pregunta: ¿de verdad hay continuidad?** Encontrar algo es que, después de indecisión + fuerza, el precio siga a favor claramente MÁS que después de la **misma vela de fuerza sin indecisión antes**, y más que una vela cualquiera, en casi todos los mercados y años. Si la vela de fuerza sola da lo mismo, la indecisión es decoración.
- **Segunda pregunta: ¿se cobra en Vantage?** Ganar después del spread, seguir ganando con el **spread doble**, ganar a la misma operación con la dirección a **cara o cruz**, no depender de 5 operaciones de suerte, aguantar el Monte Carlo con la cuenta de 10 $, y repetirlo en **2023-2026 mirado una sola vez**. Solo entonces: papel en silencio.
- **Si muere, también es respuesta:** si muere por coste (5m), el patrón no paga el spread de una cuenta pequeña; si muere sin ventaja ni antes de costes (1H/4H), la continuidad que se ve en las capturas es la que se eligió después (lección 3).
- **Nunca** se arregla una operación perdida entrando otra vez o doblando: eso vacía las cuentas pequeñas.
- **Antes de medir hace falta:** que digas "sí, esa es mi indecisión y mi fuerza" (sobre todo los números: cuerpo ≤ 25 % y mechas a los dos lados; fuerza ≥ 1 ATR y que cierre fuera de la vela pequeña), revisar 10 dibujos reales y comprobar los spreads en MT5.
