# Prerregistro · Las piezas de OrionONE, en versión abierta (17-dic-2026)

**Petición de la dueña:** "Busca todo lo que usa, estúdialo y aplícalo".

**Fuentes:**
- el video;
- la web de whaleanalytics.tech;
- el "Dossier de Backtesting" y el "White Paper" (PDF del vendedor). Ver REGISTRO, 17-dic, "¿Qué hay detrás de OrionONE?".

**Lo que no se puede reproducir:**
- NetBrut, el oscilador de intenciones y la macro propietaria: no publican la fórmula;
- el skew de opciones y el flujo de órdenes: no tenemos esos datos.

Se traduce a reglas abiertas **lo que sí describen**. Cada pieza es una estrategia de 30m con las mismas condiciones:
- 9 mercados: BTC, ETH, XAU, EUR, GBP, AUD, NZD, S&P y Nasdaq;
- periodo ene-2019 → nov-2024;
- datos: Binance y HistData, que no se usaron para diseñar estas reglas;
- velas cerradas, una posición por mercado, de lunes a viernes;
- los spreads del examen anterior (`preregistro_inicio_tendencia.md`).

## Las 5 pruebas

**A · Ruptura tras compresión de volatilidad** ("Estrategia de Ruptura de Volatilidad"; "compresión como precursor de movimientos explosivos").
- Hay squeeze si el ancho de las Bollinger (20, 2) dividido por el precio fue el mínimo de las últimas 120 velas en alguna de las 5 velas anteriores.
- Gatillo:
  - **compra** si el cierre queda por encima de la banda superior;
  - **venta** si queda por debajo de la inferior.
- Entrada al cierre más el spread. SL a 1,5 ATR14 y TP a 3 ATR14 (R:B 2, su checklist).

**B · Vuelta al equilibrio en régimen de calma** (Agente Vectorial: "desviación estadísticamente anómala de su equilibrio dinámico", y Agente de Contexto: "baja volatilidad = calma").
- Condiciones:
  - z = (cierre − EMA50) / ATR14;
  - ADX14 < 20.
- Gatillo:
  - **compra** si z ≤ −3 y la vela cierra verde;
  - **venta** si z ≥ +3 y la vela cierra roja.
- SL a 1,5 ATR14 y TP en la EMA50 de la vela de señal.
- Se descarta si el TP queda a menos de 1R.

**C · A + régimen de tendencia** (Agente de Contexto: "expansión o contracción").
- A, solo cuando la última vela de 4H cerrada está del mismo lado de su EMA50.

**D · Miedo extremo (Psico-índice, "miedo medido con VIX")**
- Solo S&P y Nasdaq.
- Señal: el VIX diario cierra ≥ 1,25 veces su media de 20 días.
- Entrada: al día siguiente, **compra** a la apertura de la vela de 30m de las 14:30 UTC.
- SL a 1 ATR14 diario y TP a 2 ATR14 diarios. Como mucho 10 días.
- Si un pico de VIX dura varios días, solo cuenta una señal cada 5 días.

**E · Rango esperado al 95 %** ("rango esperado de precios con un 95 % de confianza").
- Banda del día = apertura diaria (00:00 UTC) ± 1,96 × σ, donde σ es la desviación típica de los 20 últimos rendimientos diarios, multiplicada por la apertura.
- Gatillo:
  - **venta** si un cierre de 30m queda por encima de la banda superior;
  - **compra** si queda por debajo de la inferior.
- SL a 1,5 ATR14 y TP en la apertura del día. Se descarta si el TP queda a menos de 1R.
- Como mucho una señal por mercado y día.

**Salida por tiempo (todas):** 1152 velas de 5m (4 días), menos en D. Si en la misma vela caben el SL y el TP, cuenta el SL.

## Rival
- Por cada operación, una vela de 30m al azar de la **misma semana** y del mismo mercado, en la misma dirección.
- Mismo SL y TP en ATR, o el mismo múltiplo de R en B y E. En D, un día al azar del mismo mes.
- Semilla 20261217, 1.000 sorteos.

## Listón (5 pruebas → p ≥ 99, que es el 95 corregido: 0,05 / 5)
1. p ≥ 99 frente al rival.
2. Media > 0 con spread doble.
3. Media > 0 en ≥ 6 de 9 mercados (en D, en los 2).
4. Media > 0 en ≥ 4 de los 6 años.
5. Media > 0 sin las 5 mejores operaciones.
6. n ≥ 300 (en D, n ≥ 40).

**Qué pasa después:**
- La que apruebe va **solo a papel en vivo**.
- Las que no, se archivan.
- No se añaden piezas ni se cambian números después de ver los resultados.
