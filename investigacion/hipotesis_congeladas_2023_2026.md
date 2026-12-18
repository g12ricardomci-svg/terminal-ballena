# Hipótesis congeladas para el examen 2023–2026

Congeladas por Prado el 18-dic-2026, **sin haber mirado ningún dato de 2023 en adelante.**
Fuente: el informe de Aronson-B (`aprendizaje_10_anos_informe.md`). Si este texto y el informe no coinciden, manda este.
Después de medir no se cambia nada: ni reglas, ni umbrales, ni universo. Un fallo se apunta como fallo (lección 11).

## 0. Reglas comunes (valen para H1–H5)

**Período del examen**
- Del **2023-01-01 al 2026-11-30**, ambos incluidos.
- Diciembre de 2026 queda fuera porque está incompleto y HistData publica por meses.
- "Año" significa año natural: 2023, 2024, 2025 y 2026 (este último hasta noviembre).

**Calentamiento**
- Los indicadores se calculan sobre la serie continua desde 2016-01-01, para que EMA200, ATR y percentiles lleguen ya formados.
- Solo cuentan las señales y los eventos con fecha (día t) dentro del período del examen.
- Los datos de 2016–2022 se usan para calentar, no para medir.

**Datos**
- **Forex** (EURUSD, GBPUSD, AUDUSD, NZDUSD): HistData M1 (precio bid, EST fija; UTC = EST + 5 h).
  - Vela diaria con **corte a las 22:00 UTC**: la vela del día D va de D−1 22:00 a D 21:59 UTC.
  - Las barras del domingo pasan al lunes. Se quitan las velas con menos de 300 minutos.
  - Si falta un mes de HistData, no se sustituye con Yahoo: el hueco se apunta y el mercado se mide sin él.
- **Resto**, con Yahoo v8 diario: GC=F (oro), BTC-USD, ETH-USD, ^GSPC (S&P) y ^NDX (Nasdaq).
- **Instantánea:** antes de calcular nada, los CSV descargados se guardan con su hash SHA-256 y la fecha de descarga. Todo el cálculo se hace sobre esa instantánea, porque Yahoo puede revisar datos.

**Indicadores** (los mismos que `analisis.py` del aprendizaje)
- TR = máx(H−L, |H−C₋₁|, |L−C₋₁|).
- ATR14 = media de Wilder del TR (ewm con alpha = 1/14, adjust = False).
- EMA con span de 50 y 200 (ewm, adjust = False).
- Pendiente = (EMA50ₜ − EMA50ₜ₋₂₀) / ATR14ₜ.
- **Régimen en el día t:**
  - **Alcista:** Cₜ > EMA200, EMA50 > EMA200 y pendiente > 0,5.
  - **Bajista:** Cₜ < EMA200, EMA50 < EMA200 y pendiente < −0,5.
  - **Lateral:** todo lo demás.
- **Se usa el régimen CRUDO, día a día.** La regla del aprendizaje de "absorber los tramos de menos de 5 velas" necesita saber cuánto dura el tramo, es decir, mira el futuro. Está **prohibida** en H4 y en H5.

**Pruebas múltiples**
- Son 5 hipótesis. Con Bonferroni, **α = 0,05 / 5 = 0,01** en cada prueba con p-valor (H1, H2, H3 y H5).
- H4 no tiene p-valor, pero sigue contando en el denominador: se prefiere ser conservador.
- Todos los p-valores son de una cola, en la dirección prevista.
- Los barajados usan semilla 7.

**Tipo de hipótesis**
- **Descriptiva:** vuelve a medir un hecho del mercado. Aunque apruebe, NO da dinero; solo sirve para leer el mercado y fijar el tamaño.
- **Operable:** es una regla con entradas, salidas y costes. Solo una operable que apruebe puede pasar a cuenta demo.

---

## H1 — Rachas de volatilidad · DESCRIPTIVA (riesgo)

- **Universo:** los 9 mercados.
- **Día grande (t):** |ln(Cₜ/Cₜ₋₁)| ≥ el percentil 95 de |ln C/C₋₁| en los 252 días t−252…t−1. El percentil no incluye el día t.
- **Variables:**
  - Gₜ = 1 si hay al menos un día grande en t+1…t+5 (5 velas: en cripto son días naturales y en el resto, sesiones).
  - Se quitan los días t a los que les faltan 5 velas posteriores dentro del período del examen.
- **Medidas por mercado:**
  - P_cond = media de Gₜ en los días grandes.
  - P_inc = media de Gₜ en todos los días.
  - Cociente = P_cond / P_inc.
  - p-valor: se baraja 2000 veces el orden del indicador de "día grande" dentro del período del examen, con los mismos umbrales.
    - p = (1 + nº de barajados con cociente ≥ el observado) / 2001.
- **Medida secundaria:** para cada día grande, la media del TR de t+1…t+5 dividida por la media del TR de t−20…t−1. **El día grande se excluye**, para que no sea mecánico. Por mercado se toma la mediana.
- **n mínimo:** 25 días grandes por mercado. Un mercado que no llega cuenta como "no cumple".
- **Aprueba si** se cumplen las dos condiciones:
  - En **7 o más de los 9 mercados**: cociente ≥ 2 **y** p ≤ 0,01.
  - En **7 o más de los 9 mercados**: la mediana de la medida secundaria es ≥ 1,3.
- **Aunque apruebe**, la regla de uso del informe ("no abrir en las 3 velas siguientes") **NO queda probada**: no se mide aquí si ese filtro mejora el resultado. Para eso haría falta otra hipótesis con su propio preregistro.

## H2 — Viernes vendedor en forex · OPERABLE

- **Universo:** EURUSD, GBPUSD, AUDUSD y NZDUSD. Datos M1 de HistData (bid).
- **Días:** todos los viernes del período del examen en los que el par tenga la barra M1 de las 00:00 UTC y la vela diaria del viernes tenga 300 minutos o más.
- **Entrada:** venta al precio de apertura bid de la barra M1 de las 00:00 UTC del viernes (o la primera barra M1 a partir de esa hora, hasta las 00:10; si no hay ninguna, no se opera ese viernes).
- **ATR:** ATR14 de las velas diarias con corte a las 22 UTC, cerrado en la vela del jueves (termina el jueves a las 21:59 UTC y se conoce antes de entrar).
- **Stop:** precio bid de entrada + 1,5 × ATR. Salta si el máximo bid de alguna barra M1 entre la entrada y las 20:55 UTC llega a esa cifra.
  - La salida es al nivel del stop, o a la apertura de la barra si esta abre ya por encima.
- **Salida por tiempo:** cierre bid de la barra M1 de las 20:55 UTC del viernes (o la última barra disponible antes).
- **Coste por operación:** spread completo (EUR 1,2; GBP 1,6; AUD 1,5; NZD 1,8 pips) + 0,5 pip de deslizamiento a la entrada + 0,5 pip a la salida. No hay swap.
- **Resultado:** rᵢ = (entrada − salida − coste) / entrada × 100, en % neto.
- **Cesta del viernes:** media de los pares operados ese día. Hacen falta al menos 3 pares; si no, ese viernes no cuenta.
- **Estadístico:** t = media / (desviación típica / √n) sobre las cestas de los viernes.
- **n mínimo:** 150 viernes con cesta válida.
- **Aprueba si** se cumplen las tres condiciones:
  - Media neta de la cesta > 0 con **t ≥ 2,35**. Es p ≤ 0,01 de una cola con unos 150–200 grados de libertad. Sustituye al "t ≥ 2" del informe.
  - Media neta > 0 en **3 o más de los 4 pares**.
  - Media neta de la cesta > 0 en **3 o más de los 4 años**.
- **Nota:** la sospecha original salió de 18 pruebas, con unas p de 0,01–0,03 y en pares muy correlacionados. La probabilidad previa es baja.

## H3 — Septiembre negativo · DESCRIPTIVA (calendario), sin potencia

- **Universo:** los 9 mercados. Años: 2023, 2024, 2025 y 2026, es decir, 36 casos.
- **Retorno del caso:** cierre de la última vela de septiembre / cierre de la última vela de agosto − 1.
  - Forex con velas de corte a las 22 UTC; cripto con la vela del día natural.
- **Aprueba si** se cumplen las dos condiciones:
  - **26 o más casos negativos de 36.** Binomial con p = 0,5, una cola: P(≥ 26) = 0,0057 ≤ 0,01. Sustituye al "≥ 24" del informe, que da p = 0,033.
  - En **cada uno de los 4 años**, 6 o más de los 9 mercados son negativos.
- **Advertencia:** los 9 mercados se mueven juntos con el dólar, así que en la práctica solo hay unas 4 observaciones independientes (los años). Aunque fueran negativos los 4 años, la probabilidad por azar ya es 1/16 = 0,06.
  - Por eso, aunque apruebe, H3 queda como **"sospecha compatible", no como ventaja.** No se opera.
  - Si no aprueba, el calendario se da por ruido.

## H4 — Profundidad de los retrocesos · DESCRIPTIVA (mecánica en parte)

- **Universo:** los 9 mercados.
- **Zigzag:** exactamente la función `zigzag(x, k = 3)` de `analisis.py`.
  - Usa máximos y mínimos, y el umbral es 3 × el ATR14 del extremo.
  - Se ejecuta sobre la serie continua 2016-01-01 → 2026-11-30.
- **Tramos que cuentan:** los tríos de pivotes (p0, p1, p2) en los que:
  - la fecha de p1 es ≥ 2023-01-01 y la de p2 es ≤ 2026-11-30;
  - el régimen CRUDO en p1 va a favor del impulso p0 → p1 (alcista si p1 es un máximo, bajista si es un mínimo).
- **Medidas** (con el ATR14 en p1):
  - profundidad = |p2 − p1| / ATR;
  - % del impulso = |p2 − p1| / |p1 − p0| × 100.
- **n mínimo:** 120 retrocesos en total.
- **Aprueba si** se cumplen las tres condiciones:
  - la mediana de la profundidad está entre 4,0 y 6,5 ATR;
  - el p75 es ≤ 8,5 ATR;
  - y el porcentaje de casos por encima del 100 % del impulso es ≤ 40 %.
- **Por qué es mecánica:** el zigzag ya obliga a que la profundidad sea > 3 ATR, así que una mediana por encima de 4 es casi segura.
  - Solo informa de cuánto más allá de 3 ATR llega el retroceso y de con qué frecuencia rompe la tendencia.
  - No tiene p-valor ni da dinero. Sirve para el tamaño del SL (lección 22).
- **Nota:** las velas de forex del aprendizaje tenían el corte a las 00 UTC y ahora lo tienen a las 22 UTC. Los ATR no son idénticos, y la diferencia se considera menor.

## H5 — Entrada a favor tras un retroceso · OPERABLE

- **Universo que se evalúa:** S&P (^GSPC), Nasdaq (^NDX) y ETH-USD, en largo y en corto.
  - Oro y BTC se calculan igual, pero solo se informan: no cuentan para aprobar.
- **Señal larga en el cierre del día t.** Deben cumplirse todas las condiciones:
  1. El régimen CRUDO en t es alcista.
  2. H20 = máximo de los máximos de t−20…t−1, y d₀ es el día de ese máximo (si hay empate, el más reciente).
  3. L = mínimo de los mínimos de d₀+1…t. Se cumple que (H20 − L) ≥ 3 × ATR14ₜ.
  4. Ningún cierre entre d₀ y t queda por debajo de la EMA200 de su día.
  5. Cₜ > Hₜ₋₁ (vela de giro).
  6. Es la primera señal desde d₀ y no hay ninguna posición abierta en ese mercado.
- **Señal corta:** espejo exacto (régimen bajista, mínimo de 20 velas, rebote ≥ 3 ATR, ningún cierre por encima de la EMA200, Cₜ < Lₜ₋₁).
- **Operación:**
  - **Entrada:** Cₜ.
  - **SL:** L − 0,5 × ATR14ₜ (en corto, el máximo del rebote + 0,5 ATR). R = |entrada − SL|.
  - **TP:** entrada ± 2R.
  - Desde t+1:
    - Si la vela abre más allá del SL o del TP, se sale a la apertura.
    - Si en la misma vela se tocan el SL y el TP, **cuenta el SL**.
    - Si no se ha salido antes, se sale al cierre de t+20.
- **Costes:**
  - Spread de ida y vuelta: S&P 0,6 pt; Nasdaq 1,5 pt; ETH 0,15 % del precio de entrada.
  - Swap: tasa × precio de entrada × días naturales en posición / 365. Se cobra igual en largo y en corto. Tasa: 5 % anual en índices y 20 % en ETH.
  - Resultado en R netos.
- **Calentamiento:** la serie se calcula desde 2016. Solo cuentan las entradas con t ≥ 2023-01-01 y una salida ≤ 2026-11-30. Una operación abierta al final se cierra al último cierre.
- **n mínimo:** 30 operaciones en los 3 mercados juntos. Si no llega, H5 queda **"sin datos suficientes"**, no aprobada.
- **Aprueba si** se cumplen todas las condiciones:
  - esperanza neta ≥ +0,10R;
  - PF neto ≥ 1,2;
  - esperanza > 0 en 3 o más de los 4 años, contados por el año de entrada (un año sin operaciones cuenta como no positivo);
  - y **p ≤ 0,01** frente a la entrada aleatoria.
- **Entrada aleatoria:**
  - Para cada operación real, se toma un día al azar del mismo mercado, dentro del período del examen y con el mismo régimen crudo.
  - Se aplica la misma distancia de SL en ATR que la operación real, la misma salida (2R, SL y 20 velas) y los mismos costes.
  - Se calcula la esperanza de la muestra. Se repite 2000 veces.
  - p = (1 + nº de esperanzas aleatorias ≥ la real) / 2001.
  - El informe decía "p95"; ahora es p ≤ 0,01 por Bonferroni.
- **Decisión de Prado sobre la medida previa:**
  - H5 se mide **una sola vez en 2016–2022** con estas reglas exactas, sin tocar ningún parámetro.
  - Si allí la esperanza neta es ≤ 0, H5 se **retira** y no se examina en 2023–2026. Se apunta como fallo del aprendizaje.
  - Si es > 0, se examina tal cual. El α se queda en 0,01 en cualquier caso.

---

## Riesgos de mirar el futuro (revisados)
1. **El régimen suavizado** (absorber los tramos de menos de 5 velas) mira el futuro. **Prohibido**; se usa el régimen crudo.
2. **El umbral de día grande** del aprendizaje era el p95 de toda la muestra (lo que mira el futuro). En H1 se usa el p95 móvil de los 252 días anteriores.
3. **El zigzag** confirma los pivotes tarde. En H4 está permitido porque es descriptivo, pero **no puede usarse como señal** en ninguna regla operable.
4. **En H2**, el ATR sale de la vela del jueves, que se cierra antes de la entrada. Si la entrada se pusiera a las 22 UTC del jueves, ese ATR incluiría la vela todavía abierta.
5. **En H5**, el SL usa L, que se conoce al cierre de t, y la entrada es al cierre de t. No se usan datos de t+1 para decidir.
6. **Los datos de Yahoo** pueden revisarse: por eso la instantánea con hash. GC=F es un futuro continuo con saltos en los cambios de contrato, lo que afecta a H1 y H4 en el oro.
7. **No se repite el examen.** Cualquier cambio después de ver el resultado convierte la hipótesis en una nueva, que tendría que esperar a datos posteriores a 2026-11.
