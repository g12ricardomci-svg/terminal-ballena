# Preregistro: "la liquidez es el punto de llegada; ¿qué CAMINO hace el precio?" (Prado, 18-dic-2026)

Escrito ANTES de tocar datos para estas etiquetas. Nadie del equipo ha calculado todavía Y1, Y2 ni Y3, y nadie ha mirado ningún resultado.
Este documento no cambia el bot.

## 0 · De dónde venimos y qué pide la dueña
- **Ya medido (imán de liquidez, lección 26):**
  - El precio toca las zonas del mapa el 51 % de las veces, igual que un nivel al azar a la misma distancia.
  - Elegir primero el imán mayor da +2,2 puntos sobre lo que ya explican las distancias.
  - Poner el TP en las zonas da −0,02 y −0,05 R netos.
  - Lectura: la distancia explica casi todo el toque.
- **Lo que pide la dueña:** "la liquidez es el punto de llegada; hay que saber el CAMINO que va a recorrer y cómo, según el contexto. Mira millones de escenarios: debe haber un patrón."
- **Qué traducimos de eso:** no preguntamos SI el precio llega, sino tres cosas:
  1. **Y1:** a qué lado llega primero.
  2. **Y2:** al llegar, ¿barre y se da la vuelta, o rompe y sigue?
  3. **Y3:** ¿llega directo o tras un retroceso?
- **La pregunta de fondo:** si el CONTEXTO (tendencia, volatilidad, hora, barridos, momentum…) predice esas tres cosas MEJOR que la sola distancia, y si esa mejora paga los costes.
- **Riesgo principal:** con millones de escenarios y miles de reglas, alguna regla "funcionará" por pura suerte. Todo este documento sirve para que eso no nos engañe.

---

## 1 · Datos (lista cerrada)
| Grupo | Mercados | Fuente | Uso |
|---|---|---|---|
| Forex mayores (7) | EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD | HistData 1m (bid) | sí |
| Forex cruces (12) | EURGBP, EURJPY, EURCHF, EURAUD, EURCAD, GBPJPY, GBPCHF, GBPAUD, AUDJPY, AUDNZD, CADJPY, NZDJPY | HistData 1m | sí |
| Forex exóticos (5) | USDMXN, USDZAR, USDNOK, USDSEK, USDSGD | HistData 1m | sí |
| Oro (1) | XAUUSD | HistData 1m | **solo si se consigue 2009 → nov-2026 completo** (hoy solo hay 2019-2024 en `scratchpad/hd`). Si falta algún año, el oro queda FUERA de todo el estudio. No se mete a medias. |
| Cripto (2) | BTCUSDT, ETHUSDT spot | data.binance.vision, velas 1m | sí; empiezan en ago-2017 |

- **Carpetas con forex:** `scratchpad/revalida_x1/hd` (20 pares), `scratchpad/revision_fx_diario/hd_extra` y `scratchpad/hd` (EUR, GBP, AUD y NZD contra el USD).
- **Índices (spx, nsx):** fuera. No se pidieron, y meterlos después sería un dardo más.
- **Corte diario:** 22:00 UTC para TODOS los mercados, también los de cripto. Las sesiones (Asia 00-07 UTC, Londres 07-12 UTC) usan el día UTC, igual que `mapa_liquidez.py`.
- **Horas de mercado:**
  - Forex y oro: solo las velas que existen, sin fines de semana.
  - Cripto: 24/7.
  - "24 h" significa las 24 velas de 1H que existen a continuación (tiempo de mercado, no de reloj).
- **Calentamiento:** un instante solo entra si todas sus variables tienen la historia completa, es decir, al menos 200 velas diarias para la EMA 200 1D. En la práctica:
  - Forex empieza en 2010; USDMXN y USDZAR, a finales de 2010.
  - Cripto, hacia mar-2018.
- **Limpieza de datos (fijada ahora):**
  - **Picos:** una vela de 1m es pico si su máximo o su mínimo se aleja más de 1 ATR diario del cierre anterior Y del siguiente. Cualquier instante cuya ventana de variables o de etiqueta contenga un pico queda EXCLUIDO. No se corrige el dato.
  - **Días incompletos:** se excluye el día si le falta más del 20 % de las velas de 1m entre 07 y 17 UTC (forex y oro).
  - Se informa cuántos instantes se excluyen por cada motivo.
- **Precios:** HistData da el bid. Los toques se miden con el bid; los costes se suman aparte (§7).

## 2 · El mapa de zonas
- **Las mismas zonas que `mapa_liquidez.py` con `tf="1h"`:**
  - PDH/PDL y PWH/PWL.
  - Asia y Londres del día (también la sesión en curso, como hace el mapa).
  - EQH/EQL en 1H (120 velas) y en 4H (120 velas), con tolerancia de 0,1 ATR.
  - Números redondos.
  - Los niveles a menos de 0,1 ATR se funden en una zona; la fuerza va de 1 a 3 (categorías distintas).
  - Ventana de ±3 ATR diario y ATR diario de 14.
  - Se borran los niveles ya cruzados; los cruzados en las últimas 24 h cuentan como "barrido reciente".
- **Paso redondo:**
  - Pares sin JPY y USDSGD: 0,0050. Pares con JPY: 0,50.
  - USDMXN y USDZAR: 0,10. USDNOK y USDSEK: 0,05. Oro: 25.
  - Cripto: el número de la serie 1-2-5 más cercano (en escala logarítmica) al 1 % del cierre diario anterior. Para BTC a 45.000 sale 500.
  - El redondo solo suma confluencia: una zona que es solo "redondo" no cuenta (como hace `elegir`).
- **Precio de la zona:** el que da el mapa (media de sus niveles que no son redondos).
- **Tocar** = el máximo de una vela de 1m llega a ese precio o lo pasa (zona de arriba); el mínimo, para la de abajo.
- **Zona más cercana:** la más cercana que exista arriba (A) y la más cercana abajo (B). Si un lado no tiene zona dentro de 3 ATR, el instante queda EXCLUIDO (se cuenta cuántos).
- **El mapa se recalcula en cada instante con los datos hasta ese cierre:**
  - Para que corra rápido se escribirá en versión vectorizada.
  - **Control obligatorio antes de etiquetar:** en 500 instantes al azar (semilla 20261218), las zonas deben salir IDÉNTICAS a las de `mapa_liquidez.analizar` aplicada a los mismos datos cortados. Si una sola no coincide, no se sigue.

## 3 · Instantes de decisión y etiquetas (números fijados ahora)
- **Instante de decisión:** cada cierre de vela de 1H, con el precio P0 = cierre de esa vela.
- **Estratos fijados antes de medir** (subconjuntos, no instantes nuevos):
  - Apertura de Londres = cierre de 06:00-07:00 UTC.
  - Apertura de NY = cierre de 12:00-13:00 UTC.
  - Horas fijas en UTC, sin cambio de horario.
- **ATR** = ATR diario de 14 conocido en ese instante. **H = 24 velas de 1H.**

### Y1 · ¿Qué lado se toca primero? (3 clases)
- **"A"** = se toca primero la zona de arriba dentro de H. **"B"** = la de abajo. **"N"** = ninguna dentro de H.
- **Empate:** si las dos se tocan en la MISMA vela de 1m, el caso queda EXCLUIDO (se cuenta cuántos).
- Se mide vela a vela de 1m desde la apertura de la vela siguiente al instante.

### Y2 · Al tocar: ¿barrido y vuelta, o ruptura y continuación? (evento)
- **Evento:** la zona A o la B del instante t se toca dentro de la vela de 1H siguiente a t.
  - Las variables son las del instante t; así encaja con una orden pendiente puesta en t (§7, O2).
  - **Sin repetidos:** si la misma zona (precio a ≤ 0,1 ATR) ya dio un evento en las 24 h anteriores, no cuenta otra vez.
- **Cuentas desde el precio de la zona Z** en el primer minuto de toque, con x = 0,5 ATR y k = 3 velas de 1H:
  - **"Vuelta" (1):** se cumplen las dos condiciones:
    1. Alguna de las k velas de 1H, empezando por la que contiene el toque, CIERRA de vuelta del lado de origen.
    2. El precio llega a Z ∓ 0,5 ATR (hacia el origen) antes que a Z ± 0,5 ATR (hacia fuera), dentro de 24 h desde el toque.
  - **"Ruptura" (0):** el precio llega a Z ± 0,5 ATR (hacia fuera) antes que a Z ∓ 0,5 ATR, dentro de 24 h.
  - **"Indefinido" (2):** todo lo demás, por ejemplo que no llegue a ninguna de las dos en 24 h, o que vuelva sin cerrar dentro. Se modela como tercera clase y se informa; no se tira.
  - Si las dos barreras se tocan en la misma vela de 1m: excluido.

### Y3 · El camino: ¿llega directo o tras un retroceso? (por instante y por lado, 2 filas por instante)
- Para cada lado S (A o B), con r = 0,5 ATR desde P0 y horizonte H:
  - **"Directo" (0):** toca la zona S sin haberse alejado antes ≥ r en contra de S desde P0.
  - **"Retroceso" (1):** antes de tocar S se aleja ≥ r en contra (aunque en ese camino toque la zona del otro lado: eso es "barre el otro lado y luego va al imán") y después toca S.
  - **"No llega" (2):** no toca S dentro de H.
- Si el toque de S y el retroceso de r caen en la misma vela de 1m: excluido.

**H = 24 velas de 1H, k = 3, x = 0,5 ATR, r = 0,5 ATR. No se prueban otros valores.**

## 4 · Variables de contexto (lista CERRADA, 58)
Todas se calculan solo con velas CERRADAS hasta el instante t. Las del marco superior (4H y 1D) usan la última vela de 4H/1D cerrada, nunca la que está en curso. Las distancias van en ATR diario.

| # | Bloque | Variables |
|---|---|---|
| 1-3 | Distancia (BASE) | d_A, d_B, log(d_A/d_B) |
| 4-5 | Fuerza | fuerza de A y de B (1-3) |
| 6-17 | Tipo de zona | para A y B: ¿contiene PD, PW, sesión, EQ1H, EQ4H, redondo? (0/1) |
| 18-19 | Veces probada | toques a ≤ 0,1 ATR sin cruzarla en las últimas 120 velas de 1H, de A y de B |
| 20-21 | Edad | horas desde que se formó la zona (el nivel más antiguo), de A y de B |
| 22-23 | Segunda zona | distancia a la 2.ª zona por encima de A y por debajo de B (3 ATR si no hay) |
| 24-25 | Densidad | nº de zonas a ≤ 1 ATR arriba y abajo |
| 26-34 | Tendencia | (P0 − EMA k)/ATR, k = 20/50/200, en 1H, 4H y 1D |
| 35-37 | Pendiente | cambio de la EMA 50 en sus últimas 10 velas / ATR, en 1H, 4H y 1D |
| 38 | Volatilidad | ATR 1H 14 / ATR 1H 100 |
| 39 | Volatilidad | ATR diario 14 / ATR diario 100 |
| 40 | Compresión | rango de las últimas 24 velas de 1H / ATR |
| 41 | Asia | rango de Asia de hoy hasta t (00-07 UTC) / ATR (0 si aún no empezó) |
| 42 | Hora | hora UTC del cierre |
| 43 | Día | día de la semana (en cripto, sábado y domingo juntos) |
| 44-45 | Barridos | ¿hubo barrido de un nivel arriba / abajo en las últimas 24 h? (0/1) |
| 46-47 | Barridos | horas desde el último barrido por arriba / por abajo (tope 120) |
| 48-50 | Momentum | retorno de 1, 4 y 24 h / ATR |
| 51 | Posición | (P0 − mínimo del día) / rango del día en curso |
| 52 | Posición | lo mismo con la semana en curso |
| 53-55 | Vela previa 1H | cuerpo/rango con signo, mecha superior/rango, mecha inferior/rango |
| 56 | Gap | hueco de la apertura semanal / ATR (solo en la 1.ª vela de la semana; 0 en las demás y en cripto) |
| 57 | Grupo | mayor / cruce / exótico / oro / cripto |
| 58 | Mercado | identificador (solo en los árboles) |

- No se añaden variables ni se transforman después. No hay "volumen", "noticias" ni COT: no estaban en la lista.
- **Control de mirada al futuro:**
  - En 1.000 instantes al azar (semilla 20261218) se recalculan las 58 variables y las zonas con los datos CORTADOS en t. Tienen que coincidir exactamente.
  - Además, las etiquetas se recalculan con un código independiente en 200 instantes.

## 5 · Partición y embargo
| Bloque | Fechas | Uso |
|---|---|---|
| DECIDIR | 2010-01-01 → 2018-12-21 (cripto desde el fin del calentamiento, ~mar-2018) | entrenar los modelos y minar las reglas |
| VALIDAR | 2019-01-02 → 2022-12-21 | elegir el modelo, el umbral y qué reglas siguen |
| EXAMEN | 2023-01-02 → 13-nov-2026 (forex/oro, fin de HistData) / 30-nov-2026 (cripto) | se abre UNA vez, al final, con todo congelado |

- **Embargo:**
  - Se quitan los instantes entre el 22-dic y el 1-ene de cada frontera. Las etiquetas miran hasta 48 h, así que esto sobra.
  - Ninguna variable usa velas posteriores a t, así que no hace falta purga hacia atrás.
- **Declaración honesta de uso previo:**
  - **2023-2026:** se usó en el imán (Binance, otro mapa), en las hipótesis congeladas, en X1 y en el diario de forex.
  - **2019 → nov-2024:** fue el examen de "inicio de tendencia", de las salidas y de Orión (BTC, ETH y 9 mercados de HistData).
  - Ningún bloque es virgen. Lo que nunca se ha medido son ESTAS etiquetas (Y1-Y3) con ESTAS variables.
  - Por eso los listones son más duros que de costumbre (§8) y el examen cuenta como "examen con datos ya vistos para otras preguntas", no como datos nuevos.
- **Congelado:**
  - Antes de abrir VALIDAR, se guarda el código con su sha256 en REGISTRO.md.
  - Antes de abrir el EXAMEN, otra vez: código, modelo elegido, umbral y reglas supervivientes, con su hash.

## 6 · Modelos y minería
### 6.1 Línea base OBLIGATORIA (solo la distancia)
- **Y1:**
  - Se toma la mejor de dos, elegida en VALIDAR:
    1. Regresión logística multinomial con log d_A, log d_B y log(d_A/d_B).
    2. HistGradientBoosting con solo d_A y d_B (max_depth 3, 300 iteraciones, min_samples_leaf 1000).
  - Así la mejora no puede venir de "curvar mejor la distancia".
- **Y2:** misma pareja de modelos, pero con la geometría del evento: el lado, la distancia a la siguiente zona más allá y la distancia a la zona del lado contrario.
- **Y3:** misma pareja de modelos con el lado, la distancia a la zona S, la distancia a la zona contraria y r.
- **"Nivel vacío":**
  - Se repiten Y1-Y3 con niveles al azar a la MISMA distancia (como en el imán, semilla fija).
  - Si el contexto mejora igual con niveles vacíos, el hallazgo es de "contexto", no de "liquidez". No es una puerta de aprobación; se informa siempre.

### 6.2 Modelos con contexto (sklearn 1.9.1 instalado; sin pip install)
- Se entrenan SOLO en DECIDIR y se eligen en VALIDAR por log-loss. Rejilla fija (7 configuraciones por etiqueta):
  - **Logística** (variables estandarizadas con DECIDIR; hora, día y grupo en one-hot): C ∈ {0,01; 0,1; 1}.
  - **HistGradientBoostingClassifier:**
    - max_depth ∈ {3, 5} × max_iter ∈ {200, 500}.
    - learning_rate 0,05 y min_samples_leaf 1000.
    - Mercado, grupo, hora y día como categóricas.
    - Sin parada temprana (para no usar VALIDAR a escondidas).
    - random_state 20261218.
- **Modelo del examen:** el elegido, entrenado SOLO en DECIDIR. El que se reentrena con DECIDIR+VALIDAR se informa aparte, como secundario, y no decide nada.
- **Importancia de variables:** importancia por permutación en VALIDAR, solo para EXPLICAR. No se quitan ni se añaden variables por lo que salga.

### 6.3 Reglas simples (la "minería de millones de escenarios")
- **Discretización** con los cortes de DECIDIR:
  - Cada variable numérica, en terciles.
  - Las binarias, 2 celdas.
  - La hora en 4 bloques (00-07, 07-12, 12-17 y 17-24 UTC).
  - El día, 5 celdas (6 en cripto).
  - El mercado no se mina.
- **Regla** = una celda de 1 variable o la intersección de las celdas de 2 variables (~170 de una variable + ~14.400 de dos).
- **Objetivos (4):**
  - Y1 "A primero" (sí/no) e Y1 "B primero" (sí/no).
  - Y2 "vuelta" (sí/no).
  - Y3 "retroceso" (sí/no).
  - En total, unos 58.000 tests.
  - El número EXACTO, N_reglas, lo cuenta el script antes de calcular ningún resultado y se apunta en REGISTRO.md.
- **Efecto de una regla** = media de (y − p_base) en la celda, siendo p_base la línea base de distancia de §6.1. Es decir: lo que la regla añade A LA DISTANCIA.
- **Error estándar** agrupado por semana de calendario (todas las filas y mercados de la misma semana forman un solo grupo), porque las ventanas de 24 h se solapan y los mercados se mueven juntos.
- **Para pasar en DECIDIR** (todo a la vez):
  - |efecto| ≥ 2 puntos.
  - Celda con ≥ 2.000 casos y ≥ 50 semanas distintas.
  - p < 0,05 / N_reglas (Bonferroni; con ~58.000 es |z| ≳ 4,9).
- **Para pasar en VALIDAR:**
  - Mismo signo y efecto ≥ 1 punto.
  - p < 0,05 / (nº de supervivientes de DECIDIR).
  - Positiva en ≥ 60 % de los mercados con ≥ 200 casos.
- **Al examen pasan como mucho 10 reglas:** las de mayor z en VALIDAR. Si sobreviven más, se quedan fuera por ese orden, fijado ahora.
- El reparto Benjamini-Hochberg (q = 0,05) se informa como dato descriptivo. NO aprueba nada.

## 7 · Reglas OPERABLES (definidas ahora, con costes)
- **Común a las tres:**
  - **Dirección:** la que indica el modelo de contexto elegido.
  - **Umbral:** p* ∈ {0,50; 0,55; 0,60} sobre la clase que se opera, elegido en VALIDAR.
  - Una sola posición por mercado a la vez. Sin promediar, sin martingala, sin cobertura. SL siempre puesto desde la entrada.
  - **Horario:** no se abre nada entre 21:00 y 23:59 UTC (rollover).
  - **Ejecución:** entrada a la apertura del minuto siguiente a la señal. Las compras se llenan en el ask (bid + spread). El SL y el TP de una venta saltan cuando el ask los toca.
  - **Mismo minuto:** si el TP y el SL se tocan en el mismo minuto de 1m, cuenta como SL.

### Las tres reglas
- **O1 · Y1, ir al lado que se toca primero:**
  - Si P(A primero) ≥ p* y P(A) > P(B), compra; lo simétrico para vender.
  - TP = zona objetivo. SL = zona del lado contrario. R = distancia de la entrada al SL.
  - Salida a cierre a las 24 h si no toca ninguno.
  - Se descarta la señal si el SL queda a < 0,25 ATR (el spread se comería la R; lección 5).
- **O2 · Y2, pendiente en la zona:**
  - En el instante t, para la zona más cercana con P(vuelta) ≥ p*, se pone una orden LÍMITE de contra en Z.
  - Si en cambio P(ruptura) ≥ p*, se pone una orden STOP a favor en Z.
  - Las órdenes valen solo durante la hora siguiente. SL y TP a ±0,5 ATR de Z (1:1), con salida a las 24 h.
  - Las órdenes stop se llenan con el deslizamiento de abajo, que es más duro.
- **O3 · Y3, esperar el retroceso:**
  - Si P(retroceso hacia S) ≥ p*, se pone una orden LÍMITE en P0 ∓ r (en contra de S). TP = zona S. SL = r más allá de la entrada (1R = 0,5 ATR).
  - La orden caduca si S se toca antes de llenarse, o al llegar a H.
  - Se descarta si la zona del lado contrario queda entre P0 y la entrada.

### Costes de Vantage (cuenta estándar, 0,01 lote; valores a revisar en MT5 ANTES de medir; si MT5 da más, se usa el mayor)
- **Spread:**
  - EURUSD 1,2 pips; GBPUSD 1,5; AUDUSD, NZDUSD, USDCAD y USDCHF 1,8; USDJPY 1,5 (0,015).
  - Cruces sin JPY: 2,5 pips. Cruces con JPY: 3,0 pips (GBPJPY 0,03, como en `estudio_mercados.py`).
  - USDSGD 4 pips; USDNOK y USDSEK 30 pips; USDMXN 60 pips; USDZAR 100 pips.
  - Oro 0,30. BTC 20 $. ETH 2 $.
- **Deslizamiento:**
  - 0,2 pips por lado en forex mayores y 0,5 en los demás; 0,05 en oro; 0,02 % en cripto.
  - En las órdenes stop (O2 ruptura), el doble.
- **Noche:** cada rollover (21 UTC) que cruza una posición abierta cuesta 1 spread más, como aproximación prudente al swap.
- **Coste doble:** todo lo anterior ×2. Es obligatorio informarlo y debe seguir > 0 (§8).

### Rivales
- **Gemela al azar:** mismos instantes, mismo mercado, misma geometría de entrada, SL y TP, pero con la dirección (o la clase en O2/O3) sorteada. 1.000 sorteos con la semilla 20261218.
- **Gemela de distancia:** la misma regla con las probabilidades de la línea base de distancia y el mismo p*. Esta es LA prueba de "el contexto aporta".
- **Cuenta de 10 $:**
  - Se informa qué fracción de las operaciones tiene 1R ≤ 0,50 $ con 0,01 lote (lección 6).
  - "Operable" quiere decir que paga los costes. Si además cabe en 10 $ se dirá aparte. No se cambia la regla para que quepa.

## 8 · Criterios de aprobación (fijos; TODOS a la vez)
### Hallazgo DESCRIPTIVO (el contexto predice el camino mejor que la distancia), por etiqueta Y1, Y2, Y3
Se exige en VALIDAR y luego en el EXAMEN:
1. **Log-loss:** mejora relativa frente a la línea base de distancia ≥ 1 %. El intervalo de bootstrap por bloques de semana (2.000 réplicas) al 99,2 % (Bonferroni 0,05/3, una cola) excluye el 0.
2. **AUC** (one-vs-rest de la clase principal: A primero, vuelta y retroceso) ≥ +0,02 sobre la base.
3. **Calibración en el examen:** ECE ≤ 0,02 y pendiente de calibración entre 0,8 y 1,2.
4. **Consistencia:** mejora en ≥ 70 % de los mercados con ≥ 300 casos en el examen, y en ≥ 3 de los 4 años del examen (2023, 2024, 2025 y 2026 parcial).
5. Que no dependa de un solo grupo: la mejora debe seguir > 0 quitando el grupo que más aporta.

### Hallazgo OPERABLE
Tiene que ser descriptivo y, además, cumplir todo esto en el EXAMEN:
1. Al menos 300 operaciones en el examen y 500 en VALIDAR (si no se llega: "sin veredicto", no "aprobado").
2. **Media neta en R > 0** con los costes de §7, y p unilateral (error agrupado por semana) < 0,05 / N_operables. N_operables = todas las variantes evaluadas en VALIDAR: 3 reglas × 3 umbrales + hasta 10 reglas minadas, cada una con su operativa natural de O1-O3.
3. **Sharpe deflactado** (Bailey y López de Prado) ≥ 0,95, con N de pruebas = N_operables + 7 configuraciones × 3 etiquetas + N_reglas. Se cuentan los dardos de verdad, no solo los que se ven.
4. Media > 0 con el **coste doble**.
5. Media > 0 **sin las 5 mejores** operaciones.
6. **≥ 3 de 4 años** del examen positivos.
7. **≥ 60 % de los mercados** con ≥ 20 operaciones, positivos. Ningún mercado aporta más del 40 % de la ganancia.
8. Por encima del **p99 de la gemela al azar** Y, en media, ≥ +0,03 R sobre la **gemela de distancia**.
9. El mismo signo en el estrato Londres, en el estrato NY y en el resto de horas. No tiene por qué pasar en cada estrato; solo se pide que el signo no se dé la vuelta.

### Qué NO pasa
- Pasar solo en VALIDAR y no en el EXAMEN = NO PASA.
- Pasar lo descriptivo y no lo operable = "DESCRIPTIVO": sirve para LEER el gráfico, no para operar (como las lecciones 19 y 26).

## 9 · Prohibido (sin excepciones)
- Abrir el EXAMEN más de una vez o mirar alguna parte de él antes de tiempo, aunque sea un mercado o un año.
- **Rescatar después de ver el examen:** filtros nuevos, otro H, k, x o r, otro umbral, quitar mercados o años, "solo Londres"… Cualquier idea nueva va a un preregistro NUEVO con datos que este estudio no haya tocado. Hoy no los hay.
- Martingala, promediar a la contra, "recovery" o cobertura sin SL.
- Cambiar la lista de variables, los mercados o la rejilla una vez visto VALIDAR. Si hay un error de código, se corrige, se apunta con fecha y porqué, y se repite TODO desde DECIDIR. El error se cuenta como dardo.
- Presentar como hallazgo la importancia de una variable o un gráfico bonito de un caso.

## 10 · Presupuesto de cómputo (4 CPU, 15 GB RAM)
- **Tamaño esperado:**
  - Forex: 24 pares × ~15 años × ~6.200 cierres de 1H ≈ 2,2 millones de instantes.
  - Cripto: 2 × ~8,7 años × 8.760 ≈ 150.000. Oro, si entra: ~95.000.
  - **Total:** ≈ 2,4 millones de instantes, ~4,8 millones de filas para Y3 y del orden de 1 millón de eventos Y2.
  - Las ~58.000 reglas y las 7 × 3 configuraciones son los "millones de escenarios".
- **Proceso:**
  - Un mercado cada vez y 4 procesos en paralelo (≤ 3 GB cada uno).
  - Las variables se guardan en float32: ~2,4 M × 58 × 4 bytes ≈ 0,6 GB.
  - Etiquetas de 1m: primero se buscan los extremos con la 1H y luego se afina el minuto exacto con la 1m.
- **Muestreo (fijado ahora, sin mirar resultados):**
  - Si la tabla de DECIDIR supera los 8 GB o un ajuste tarda más de 2 h, se entrena solo con los instantes de hora PAR (determinista, sin semilla).
  - VALIDAR y EXAMEN se evalúan siempre completos.
- **Tope:** si el cálculo completo supera las 12 h de máquina, se para y se informa. No se recorta el diseño por dentro.

## 11 · La apuesta de Prado (escrita antes, para calificarla después)
- **Y1:** el contexto mejora el log-loss en menos del 1 %; la distancia lo explica casi todo. Lo que más aporte será el momentum de 1-4 h y la posición en el rango, no la "liquidez". Con niveles vacíos, la mejora será parecida.
- **Y2:** algo de inclinación hacia la ruptura y continuación al romper zonas de stops en horas activas (Osler, lección 26), pero con un efecto de pocos puntos.
- **Y3:** "retroceso" depende sobre todo de la distancia a la zona y de la volatilidad relativa.
- **Operables:** ninguna paga el coste doble.
- Si me equivoco, mejor: se apunta en LECCIONES.md.

---

## Qué cuenta como encontrar algo (para la dueña, en simple)
- **Vamos a mirar millones de momentos:** cada hora de 24 pares de forex, del oro (si conseguimos todos los años) y de BTC y ETH, desde 2010.
  - En cada momento miramos la zona de liquidez de arriba y la de abajo.
  - Apuntamos tres cosas:
    1. a cuál llega primero;
    2. si al llegar la barre y se da la vuelta, o la rompe y sigue;
    3. si va directo o hace antes un retroceso.
- **Ya sabemos que lo más cerca se toca antes.** Eso no es un patrón: es la distancia. Por eso cada idea compite contra un "rival tonto" que SOLO mira la distancia. Encontrar algo es ganarle a ese rival.
- **Cuantas más cosas probamos, más "patrones" aparecen por casualidad.** Con 58.000 combinaciones, unos cientos parecerán buenos solo por suerte. Por eso el listón sube con el número de pruebas, y lo que gana en 2010-2018 tiene que volver a ganar en 2019-2022.
- **Al final, UNA sola vez,** se mira 2023-2026 con todo congelado. Si ahí falla, se acabó: no se arregla con un filtro.
- **Hay dos premios distintos:**
  - **"Descriptivo"** = el contexto adivina el camino un poco mejor que la distancia, todos los años y en la mayoría de los mercados. Sirve para LEER el gráfico, como el enfoque o el mapa, pero no da dinero por sí solo.
  - **"Operable"** = además gana dinero después de pagar el spread de Vantage, también con el spread doble, sin depender de 5 operaciones de suerte, en la mayoría de los mercados y años, y mejor que la misma regla con la dirección echada a cara o cruz.
- **Si no sale nada, también es una respuesta:** querrá decir que la liquidez marca DÓNDE puede ir el precio, pero que el CAMINO (cuándo, por dónde, si barre o rompe) no se puede anticipar con lo que se ve en el gráfico mejor que con la regla "lo más cercano primero". Eso protege la cuenta tanto como encontrar una ventaja.
- **Antes de medir nada hace falta:**
  - Que la dueña diga "sí, esas son las preguntas".
  - Revisar los spreads en MT5.
  - Descargar cripto 1m de Binance (y el oro completo, si se quiere).
  - Que el código del mapa pase el control de las 500 zonas idénticas.
