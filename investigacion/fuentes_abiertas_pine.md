# Fuentes abiertas de trading en GitHub (Pine Script, SMC/ICT, sesiones, estrategias)

Autor: Murphy (fuentes) · Fecha: 20-dic-2026 · Alcance: solo github.com / api.github.com / raw.githubusercontent.com.

**Antes de leer:**
- Esto es una lista de **ideas con su fuente**, no de cosas que funcionen. **Nadie ha medido ninguna de estas reglas**
  con nuestros datos. No copio números de rentabilidad de los autores: no cuentan.
- **Licencias:** MPL-2.0 y GPL-3.0 obligan a publicar con la misma licencia el código copiado o derivado. Por eso
  **no se copia ni una línea** de esos repos en `tradingview/mapa_institucional_senales.pine`: solo se describe la idea con
  palabras propias y se cita. Con MIT se podría copiar código dejando el aviso de copyright, pero aquí tampoco se ha
  copiado nada. CC BY-NC-SA (LuxAlgo) prohíbe el uso comercial: solo se toma la idea.
- Leyenda: **[YA]** = ya está en v7.1 · **[PARECIDA]** = tenemos algo cercano pero con otra definición · **[NUEVA]** = no la tenemos.
- Cómo lo comprobé: busqué con `gh api search/repositories` y `search/code` y leí los README y el código fuente por
  raw.githubusercontent.com. La API `repos/.../contents` estaba bloqueada en esta sesión; por eso los ficheros los
  encontré con la búsqueda de código o en los README.

---

## 1. Fuentes revisadas

### 1.1 Listas curadas (índices, no enseñan reglas por sí mismas)

| # | Fuente | Licencia | Para qué sirve |
|---|---|---|---|
| L1 | [pAulseperformance/awesome-pinescript](https://github.com/pAulseperformance/awesome-pinescript) | MIT | Índice de Pine: documentación oficial, PineCoders, indicadores destacados (p. ej. *ICT Killzones Pivots TFO* en TradingView) y el artículo oficial sobre **repintado**. |
| L2 | [wilsonfreitas/awesome-quant](https://github.com/wilsonfreitas/awesome-quant) | Sin fichero de licencia (todos los derechos reservados por defecto; enlazar sí se puede) | Índice de librerías quant: backtesting, datos y calendarios de mercado. Útil para herramientas, no para reglas de SMC. |
| L3 | [paperswithbacktest/awesome-systematic-trading](https://github.com/paperswithbacktest/awesome-systematic-trading) | Sin fichero de licencia | Índice de librerías y de estrategias basadas en papers académicos (enlazan a su web, fuera de nuestro alcance). La sección de libros lista títulos comerciales; no aloja PDFs. |
| L4 | [wangzhe3224/awesome-systematic-trading](https://github.com/wangzhe3224/awesome-systematic-trading) | MIT | Índice parecido a L3. **No pude leer su README** (no estaba en la ruta raw habitual); solo lo cito. |
| L5 | [just-nilux/awesome-tradingview](https://github.com/just-nilux/awesome-tradingview) | Sin licencia | Lista de scripts y bots de TradingView. Poco contenido de SMC. |

### 1.2 Indicadores y estrategias con reglas concretas

**F1. [joshyattridge/smart-money-concepts](https://github.com/joshyattridge/smart-money-concepts)** — MIT, unas 2.350 ★, librería Python.
Es la referencia abierta más usada para pasar SMC a código. Fichero leído: `smartmoneyconcepts/smc.py`.
- FVG: 3 velas. Es alcista si el máximo de la vela 1 queda por debajo del mínimo de la vela 3 y la vela 2 es alcista (al revés para el bajista). Se da por **mitigado** cuando una vela posterior toca el borde más cercano del hueco con la mecha. **[YA]**, aunque nosotros además pedimos desplazamiento (cuerpo ≥ 0.8 ATR con volumen).
  ⚠️ El código marca el FVG en la vela 2 usando la vela 3 (`shift(-1)`), así que mira al futuro si se usa en vivo. Si alguna vez la usamos para medir, hay que desplazar la señal una vela.
- Swing high/low: el máximo más alto entre las N velas de antes y las N de después (por defecto N = 50). Necesita N velas futuras para confirmarse. **[PARECIDA]**: nuestros pivotes usan `pivLen`.
- BOS/CHoCH: con 4 swings alternos (bajo-alto-bajo-alto), un **BOS alcista** requiere bajo1 < bajo2 < alto1 < alto2, es decir, máximos y mínimos crecientes. Un **CHoCH alcista** es la ruptura contra la estructura anterior. Opción `close_break`: la ruptura cuenta solo si **cierra** más allá, no si solo la mecha lo pasa. **[NUEVA]**: v7.1 no tiene BOS/CHoCH.
- Order block alcista: cuando una vela **cierra** por encima del último swing high, el OB es la vela con el mínimo más bajo entre ese swing y la ruptura (el rango alto-bajo de esa vela). Queda **invalidado** cuando el precio baja de su mínimo; entonces pasa a "breaker". **[NUEVA]**
- Liquidez: dos o más swings de máximos (o de mínimos) separados por menos de un % del rango total. Se considera "barrida" cuando el precio la cruza. **[YA]**: nuestras EQH/EQL usan una tolerancia del 0.15 % del ATR.
- Sesiones (UTC por defecto): killzone de Asia 00-04, apertura de Londres 06-09, Nueva York 11-14 y cierre de Londres 14-16. **[PARECIDA]**: nuestras ventanas son Londres 07-10 y Nueva York 12-15 UTC.

**F2. [lchabrand/fts-ict-tradingview-indicators](https://github.com/lchabrand/fts-ict-tradingview-indicators)** — MPL-2.0, Pine v6. Son 3 indicadores escritos "desde las definiciones públicas de ICT". Todo se decide al cierre de vela y nada se redibuja en el pasado.
- *FTS ICT Concepts* (`fts-ict-concepts.pine`):
  - Killzones en hora de **Nueva York**, que se ajustan solas al cambio de horario: Asia 20:00-00:00, Londres 03:00-05:00, NY 08:30-11:00, cierre de Londres 11:00-12:00, y ventanas opcionales "Silver Bullet" 10-11 y 14-15. **[PARECIDA]**: las nuestras están fijas en UTC y **no siguen el horario de verano**.
  - El máximo y el mínimo de cada killzone quedan como liquidez **hasta que una mecha los cruza**. También dibuja PDH/PDL (máximo y mínimo del día anterior) y PWH/PWL (de la semana anterior). **[NUEVA]**
  - Precios de apertura de referencia: medianoche, 08:30 y 09:30 de NY. **[NUEVA]**
  - FVG con un tamaño mínimo de 0.1 × ATR(14). **IFVG (FVG invertido)**: un FVG se invierte cuando una vela **cierra** más allá de su borde lejano, y la inversión termina cuando otra vela cierra de vuelta más allá del otro borde. **[NUEVA]** (IFVG y tamaño mínimo en ATR).
  - BOS/CHoCH confirmados **por cierre**, no por mecha. El primer cruce contra la estructura es CHoCH y los siguientes a favor son BOS. **[NUEVA]**
  - Premium/discount calculado sobre **la última pierna que hizo un BOS/CHoCH**: desde el swing donde empezó hasta el extremo alcanzado después, con el 50 % como equilibrio. **[PARECIDA]**: nosotros usamos la mitad del rango de las últimas 50 velas.
  - Sesgo diario: la dirección del último cierre **diario** más allá de un swing diario (2 días a cada lado), leído al cierre de ayer para que no cambie durante el día. **[PARECIDA]**: nuestro filtro de TF superior es la EMA50.
- *FTS Breaker & Unicorn* (`fts-breaker-unicorn.pine`):
  - **Breaker alcista**: se forma un swing high, el precio cae por debajo del swing low anterior (barre la liquidez vendedora) y luego **cierra** por encima de ese swing high. La zona es la última vela alcista del tramo que hizo el swing high, con techo en el propio swing high. **[NUEVA]**
  - **Unicornio**: un breaker que se solapa con un FVG del movimiento que rompió y que no se rellenó con un cierre antes de la ruptura. **[NUEVA]**
  - La zona se marca "probada" en el primer regreso del precio. Se borra cuando una vela **cierra** más allá de su lado lejano, o a las 100 velas. **[NUEVA]**: caducidad por tiempo.
- *FTS SMT Divergence* (`fts-smt.pine`):
  - **SMT bajista**: un mercado supera su swing high y el mercado correlacionado no supera el suyo en la misma vela ni antes (por defecto NQ frente a ES). Por defecto solo cuenta con swings "estructurales", es decir, los que originaron un BOS. **[NUEVA]**. Para nosotros podría ser oro frente a plata, o EURUSD frente a GBPUSD.
- Nota: el indicador **no da entradas, SL ni TP**. Solo dibuja contexto.

**F3. [TradingSignalBot/tradingview-strategies](https://github.com/TradingSignalBot/tradingview-strategies)** — MIT, Pine v6. Son 8 estrategias con todas las reglas escritas en la cabecera. El README advierte que no publican resultados.
- *London breakout* (`indicators/london-breakout.pine`):
  - El rango asiático va de las 19:00 de NY a las 08:00 de Londres. Entre las 08:00 y las 11:00 de Londres, la **primera** vela que cierra por encima del rango da BUY y la primera que cierra por debajo da SELL. Solo cuenta la primera ruptura del día.
  - **Filtro:** el día se salta si el rango asiático mide más de **0.6 × el ADR de 14 días**, o si le falta alguna vela.
  - SL en el otro lado del rango (o en su mitad). TP en múltiplos de R. **[NUEVA]**
- *Liquidity sweep* (`indicators/liquidity-sweep.pine`):
  - Los niveles son el **máximo y el mínimo del día anterior**, con el día contado de 17:00 a 17:00 de NY. Entre las 03:00 y las 12:00 de NY, si una vela cruza el nivel y **una de las 4 velas siguientes cierra de vuelta dentro** (contando la que rompió), ese cierre es la señal. Si no pasa, el nivel queda anulado ese día.
  - SL más allá del extremo del barrido + 0.1 × ATR(14).
  - Cada nivel se usa una vez al día. Se salta el día si hay un hueco de más de 72 h.
  - **[PARECIDA]**: nuestro barrido usa liquidez de pivotes, exige el cierre de vuelta **en la misma vela** y no limita a una vez por nivel. Los PDH/PDL como nivel, la ventana de 4 velas y el SL con colchón de 0.1 ATR serían **[NUEVA]**.
- *Break and retest* (`indicators/break-and-retest.pine`):
  - El nivel es un swing confirmado de 5 velas a cada lado, que solo se usa cuando la quinta vela posterior ha cerrado.
  - La ruptura cuenta solo si el cierre queda **≥ 0.75 × ATR(14)** más allá del nivel. El retest debe llegar en las **12 velas** siguientes: la vela toca el nivel (con un margen de 0.1 ATR) y cierra del lado roto. Si antes una vela cierra de vuelta a través del nivel, el setup se anula.
  - SL más allá del extremo de la vela de retest + 0.1 ATR, con un mínimo de 0.5 ATR desde la entrada. **[NUEVA]**. El SL mínimo de 0.5 ATR es **[YA]**: es nuestro "riesgo mínimo 0.5 ATR".

**F4. [Ahmed-GoCode/Quant-Edge-Indicators](https://github.com/Ahmed-GoCode/Quant-Edge-Indicators)** — MPL-2.0, unas 87 ★, Pine v6.
- *Trio Liquidity*: es un barrido en **dos velas**. La vela de barrido hace un mínimo por debajo del mínimo más bajo de las 10 velas anteriores. La vela **siguiente cierra por encima del MÁXIMO de la vela de barrido**, y eso da BUY (al revés para SELL). **[NUEVA]**: la confirmación es más exigente que nuestro "cierra de vuelta por encima del nivel".
- *Larry Connors RSI-2*: compra si el cierre está por encima de la SMA200 y el RSI(2) baja de 10. Sale cuando el RSI(2) supera 70 **o tras 3 velas**. El script **no pone stop**. **[NUEVA]**: es reversión a la media y no encaja con nuestro estilo, pero la salida por tiempo sí es interesante.
- *Turtle*: ruptura de Donchian, ver F8.

**F5. [DmytroPalahin/sessions-indicator](https://github.com/DmytroPalahin/sessions-indicator)** — MPL-2.0, Pine v6, con tests (CI).
- Sesiones de Asia, Frankfurt, Londres y NY, cada una **en la hora local de su ciudad**, de modo que siguen solas el horario de verano. **[PARECIDA]**
- El máximo y el mínimo de cada sesión se quedan en el gráfico hasta que el precio los cruza. **[NUEVA]**
- **Opening range** e **initial balance** (la primera hora de Frankfurt y de NY), con su tamaño comparado con su media. **[NUEVA]**
- Rango del día frente al **ADR**. **[NUEVA]**

**F6. [ak2k2/Custom-AAVWAP-Pinescript](https://github.com/ak2k2/Custom-AAVWAP-Pinescript)** — MPL-2.0.
- Dibuja tres VWAP anclados de forma automática: al swing low, al swing high y a la vela de **mayor volumen** dentro de un periodo de búsqueda. **[NUEVA]**: no tenemos VWAP. ⚠️ En forex/CFD de TradingView el "volumen" es de ticks del bróker y no es volumen real.

**F7. [ivrwealth-ui/trading-library](https://github.com/ivrwealth-ui/trading-library)**, libro *Swing Trading* — **CC BY 4.0** (solo ese y otros 3 libros; los demás del repo son "todos los derechos reservados"). El propio autor avisa de que el texto está redactado con IA y revisado por personas.
- Régimen: hay tendencia alcista si el precio está **por encima de una media de 50 con pendiente positiva** y forma máximos y mínimos crecientes. Una media de 50 **plana** indica rango. **[PARECIDA]**: usamos la EMA50 del TF superior pero no miramos su pendiente.
- Pullback de continuación: tendencia confirmada, retroceso ordenado hacia la **EMA20** y vela de giro como gatillo. SL bajo el mínimo del retroceso. TP en el **máximo previo** del swing. **[NUEVA]**: nuestro gatillo es el FVG, no la EMA20.
- Breakout y retest: nivel tocado **2 veces o más**, cierre por encima con volumen creciente, retest que aguanta. SL bajo el mínimo del retest. TP por medida del rango (altura del rango proyectada desde la ruptura). **[NUEVA]**
- Range fade: rango con techo y suelo tocados 2 veces o más y media de 50 plana. Se entra en el borde con vela de giro, SL justo fuera del rango y TP en el borde opuesto o en la mitad. **[NUEVA]**

**F8. [timoanttila/turtle-trading](https://github.com/timoanttila/turtle-trading)** — GPL-3.0.
- Entrada en la ruptura del máximo o mínimo de **20 velas**. Salida por la ruptura contraria de **10 velas** o por un stop a **2 × ATR(20)**. Piramidación cada 1 × ATR, con un máximo de 2 entradas. **[NUEVA]**
- También dibuja PDH/PDL y la apertura del día en marcos de 4H o menos. **[NUEVA]**

**F9. [RouZuoMong2003/SmartMoneyConcepts-LuxAlgo](https://github.com/RouZuoMong2003/SmartMoneyConcepts-LuxAlgo)**: espejo del indicador *Smart Money Concepts* de LuxAlgo. Licencia **CC BY-NC-SA 4.0** (sin uso comercial). Es un espejo hecho por un tercero, así que solo tomo ideas.
- EQH/EQL: dos pivotes cuentan como "iguales" si su diferencia es menor que **0.1 × ATR**. **[YA]**: usamos 0.15 ATR.
- FVG con **umbral automático**: el cuerpo porcentual de la vela central debe superar **2 veces la media histórica** de esos cuerpos. **[PARECIDA]**: nuestro umbral es fijo, 0.8 ATR.
- Premium/discount con una **franja de equilibrio** del 47.5 % al 52.5 % del rango de swing. **[NUEVA]**: no operar cuando el precio está "en medio".

**F10. [loopofM/wyckoff-indicator](https://github.com/loopofM/wyckoff-indicator)** — MIT.
- Clímax de compra (BC): pico de volumen (más de 1.5 × su media de 20) que coincide con un nuevo máximo de 10 velas en tendencia alcista (precio sobre la EMA50 y sobre la EMA100 de un TF superior). Clímax de venta (SC): lo mismo en el lado bajista. **[PARECIDA]**: tenemos un "volumen institucional" de 1.6 × la media de 20.
- ⚠️ Calidad baja: exige `close == lastResistance` (casi nunca se cumple) y llama "acumulación" a algo que exige tendencia alcista, que no es Wyckoff clásico. Solo sirve como idea de "volumen alto en un extremo".

**F11. [pinecoders/pine-utils](https://github.com/pinecoders/pine-utils)** — GPL-3.0. Fragmentos de código y buenas prácticas. Lo útil para nosotros es la regla anti-repintado: los datos del TF superior se piden con `[1]` y `lookahead_on`. **[YA]**: v7.1 lo hace así (`close[1]`, `ema[1]`, `lookahead_on`).

---

## 2. Reglas ya incluidas en v7.1

| Regla de v7.1 | Fuentes abiertas que enseñan lo mismo o algo muy parecido | Diferencias a tener en cuenta |
|---|---|---|
| Gatillo: retest de un FVG vivo y cierre a favor | F1 (FVG + mitigación), F2 (FVG), F9 | F2 exige un tamaño mínimo de 0.1 ATR y F9 un umbral automático; nosotros exigimos cuerpo ≥ 0.8 ATR con volumen. F1 da el FVG por mitigado al primer toque de mecha. |
| Barrido de liquidez en las últimas 20 velas (mecha que toma SSL/BSL y cierra de vuelta) | F1 (liquidez barrida), F3 (sweep), F4 (Trio) | F3: niveles PDH/PDL y 4 velas para volver. F4: la vela siguiente debe superar el máximo de la vela de barrido. |
| EQH/EQL como liquidez | F1 (% del rango), F9 (0.1 ATR) | Nuestra tolerancia es 0.15 ATR. |
| EMA144 y EMA rápida frente a lenta | Ninguna fuente revisada usa la 144 ni este filtro "IA". Es propio. | — |
| Tendencia en TF superior (EMA50, sin repintar) | F10 (EMA de TF superior), F7 (media 50), F11 (anti-repintado) | F7 pide además que la pendiente sea positiva. F2 usa la estructura diaria en lugar de una media. |
| Killzones Londres 07-10 / NY 12-15 UTC | F1 (06-09 / 11-14 UTC), F2 (03-05 / 08:30-11 NY), F5 | Nuestras horas son fijas en UTC y **no siguen el horario de verano**. F2 y F5 sí lo hacen. |
| Vela de cierre en el tercio fuerte | Ninguna fuente abierta revisada (viene de Nison y Brooks, que no son abiertos) | — |
| Premium/discount (mitad del rango de 50 velas) | F2 (50 % de la última pierna BOS/CHoCH), F9 (rango de swing con franja 47.5-52.5 %) | El rango de referencia es distinto. |
| No entrar tras 2 velas fuertes en contra | Ninguna fuente abierta revisada | — |
| TP en liquidez real, como máximo 5R | F3 usa múltiplos fijos de R; F7 apunta al máximo previo o a la medida del rango | Ninguna limita el TP a 5R. |
| Riesgo mínimo de 0.5 ATR | F3 (break and retest: SL ≥ 0.5 ATR) | Coincide. |
| Riesgo ≥ 8 × spread | Ninguna fuente revisada | — |
| Sin señales el viernes ≥ 16:00 UTC | F3 se salta días tras huecos de más de 72 h (idea cercana) | — |
| Volumen institucional (1.6 × media de 20) | F10 (1.5 × media de 20) | El volumen en FX/CFD es de ticks. |

---

## 3. Ideas nuevas para una versión futura (sin medir, necesitan preregistro)

Ninguna de estas ideas está probada. Cada una debería entrar en un preregistro propio (hipótesis, datos, costes y
criterio de rechazo decididos **antes** de mirar resultados), igual que `preregistro_confluencia_v7.md`. Están
ordenadas por lo fácil que es medirlas con lo que ya tenemos, no porque una sea "mejor" que otra.

1. **PDH/PDL como liquidez prioritaria** (F2, F3, F5, F8). Añadir el máximo y el mínimo del día anterior (y de la semana anterior) a las listas BSL/SSL. Medible: ¿cambia el resultado si solo cuentan los barridos de PDH/PDL?
2. **Barrido con ventana de N velas** (F3). Hoy el cierre de vuelta debe ocurrir en la misma vela. Variante: que ocurra en las 4 velas siguientes al primer cruce, con cada nivel usado una sola vez al día.
3. **Barrido confirmado en dos velas** (F4). La vela posterior al barrido debe cerrar más allá del máximo (o mínimo) de la vela de barrido.
4. **SL con colchón de 0.1 ATR más allá del extremo del barrido** (F3). Hoy el SL va más allá del FVG tocado. Variante de salida para comparar.
5. **Killzones que siguen el horario de verano** (F2, F5). Definir las ventanas en hora de Londres y de NY en lugar de UTC fija. Es casi un arreglo técnico, pero cambia qué velas entran, así que también hay que medirlo.
6. **Filtro de rango asiático** (F3, London breakout). No operar en Londres si el rango asiático mide más de 0.6 × el ADR de 14 días. Es una regla simple y fácil de medir.
7. **BOS/CHoCH por cierre** (F1, F2). Exigir un CHoCH o BOS a favor (cierre más allá del último swing) antes del retest del FVG.
8. **Premium/discount de la última pierna** (F2) con **franja neutra 47.5-52.5 %** (F9). Es una alternativa a nuestro rango de 50 velas.
9. **IFVG** (F2). Un FVG roto por un cierre se convierte en zona de sentido contrario. Daría señales nuevas, así que necesita un estudio aparte.
10. **Breaker y unicornio** (F2). Un OB fallido tras un barrido, solapado con un FVG. Las definiciones son claras y verificables al cierre.
11. **Order block como zona de retest** (F1): la vela con el mínimo más bajo antes de la ruptura del swing, invalidada si el precio pierde su mínimo.
12. **Caducidad de zonas por tiempo** (F2: 100 velas). Hoy los FVG viven hasta rellenarse o hasta el máximo de cajas.
13. **Ruptura mínima de 0.75 ATR** para dar por buena una ruptura de nivel (F3), y **retest en 12 velas como máximo**.
14. **Pendiente de la EMA50 del TF superior** (F7). Exigir que la media suba para comprar, además de que el precio esté por encima.
15. **Divergencia SMT** (F2). Oro frente a plata, o EURUSD frente a GBPUSD. Necesita datos de dos mercados alineados vela a vela.
16. **VWAP anclado al último swing o a la vela de mayor volumen** (F6). Con la advertencia de que en FX el volumen es de ticks.
17. **Salida por tiempo** (F4, Connors: 3 velas). Cerrar si en N velas no se alcanza el TP1. Variante de salida.

---

## 4. Descartadas y por qué

| Repo | Motivo |
|---|---|
| [sebastianresearcher/financial-market-trading-books-pdf](https://github.com/sebastianresearcher/financial-market-trading-books-pdf) | **Descartado por licencia.** Según su descripción aloja "100+ PDF books" de mercados, que son libros comerciales con copyright y sin licencia de redistribución. No lo abrí ni descargué nada. |
| Libros de `ivrwealth-ui/trading-library` que no son CC BY 4.0 (p. ej. *Price Action Playbook*, *Quant Trading*, *Risk Management*) | **Descartados por licencia** para este trabajo: son "todos los derechos reservados" (se pueden leer, no redistribuir). Solo usé *Swing Trading*, que es CC BY 4.0. |
| [RouZuoMong2003/SmartMoneyConcepts-LuxAlgo](https://github.com/RouZuoMong2003/SmartMoneyConcepts-LuxAlgo) (como código) | CC BY-NC-SA 4.0, sin uso comercial, y además es un espejo de un tercero. **No se reutiliza código**; solo se citan 3 ideas (F9). |
| [yusin99/Tradingview-Indicator---Pivots-and-Killzones](https://github.com/yusin99/Tradingview-Indicator---Pivots-and-Killzones) | Dice ser MIT, pero su README afirma que la lógica viene del indicador de TFO publicado en TradingView. **El origen de la licencia es dudoso**, así que lo descarto. La misma idea está en F2 y F5 con licencia clara. |
| [Prasad1612/smart-money-concept](https://github.com/Prasad1612/smart-money-concept), [AlphaCoreICT/AlphaCore](https://github.com/AlphaCoreICT/AlphaCore), [samiath17/smc-tradingview-indicator](https://github.com/samiath17/smc-tradingview-indicator) | **Sin licencia** declarada, lo que equivale a todos los derechos reservados. No se usan. |
| Familia `jayadevrana/pinescript-*`, `sivafalcon18-falcon/*` y repos similares con 0 ★ | Parecen repos de relleno o SEO con descripciones repetidas. No son fiables. |
| [loopofM/wyckoff-indicator](https://github.com/loopofM/wyckoff-indicator) | No lo descarto del todo, pero su lógica es floja (ver F10). Solo vale como idea general. |
| Estrategias de scalping de Quant-Edge (*EURUSD 1M*, *BTCUSD 5M*) | Apilan muchos indicadores, operan en 1-5 minutos sin costes y no se parecen a nuestro enfoque. No se aprovechan. |
| [wangzhe3224/awesome-systematic-trading](https://github.com/wangzhe3224/awesome-systematic-trading) | No descartado por licencia (es MIT). Simplemente **no pude leer el README** por la ruta raw. Queda pendiente. |

---

### Notas de método
- Todo es lectura de README y de código. **No se ejecutó nada** ni se instaló ningún paquete.
- Lo que digo de cada script es lo que hace **su código o su cabecera**, no lo que promete su marketing.
- En los repos con pocas estrellas, que tengan licencia no garantiza que el autor tuviera derecho a ponerla. Para los
  conceptos ICT/SMC, que son ideas públicas, eso importa poco porque no copiamos código.
