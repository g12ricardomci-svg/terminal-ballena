# Las 4 entradas de EMA de la dueña → reglas exactas (borrador para revisión visual, 18-dic-2026)

**Origen**
- La dueña mandó ~20 imágenes de la web y un texto con 4 tipos de entrada y salida con EMAs: cruce, retroceso a la zona de valor, rebote en EMA y triple EMA en abanico.
- Las imágenes son de tutoriales: pullback a la EMA 20/50 con vela de confirmación, "EMA bounce", "20/50 EMA pullback", cruce dorado 20/50, "double EMA" 5/20 y cruce con buena o mala separación.

**Aviso de Graham:** las imágenes de tutoriales se eligen **después** de ver el resultado. Siempre salen perfectas. Por eso aquí se dibujan casos al azar, sin resultado.

**Común a las 4**
- Marco temporal: **4H**, porque en 30m el spread se come el SL.
- Velas cerradas; ATR = ATR14.
- Venta = espejo.
- Mercados: los 9, de 2019 a nov-2024.

**Los números de abajo son la propuesta de Graham.** La dueña puede corregirlos al revisar los dibujos.

## E1 · Cruce con pendiente y separación (texto: "cuerpo sólido, separación clara, pendiente inclinada, evitar líneas planas")
- La EMA20 cruza por encima de la EMA50.
- En las 3 velas siguientes, entra la primera vela que cumpla todo esto:
  - es alcista;
  - su cuerpo es ≥ 60 % de la vela;
  - cierra por encima de las dos EMAs.
- Además, en esa vela:
  - la EMA20 subió ≥ 0,3 ATR en las últimas 5 velas (no plana);
  - la distancia entre la EMA20 y la EMA50 creció en cada una de las 2 últimas velas (se separan).
- Entrada al cierre.
- SL: mínimo de las 10 últimas velas − 0,1 ATR.
- Salida: la EMA20 vuelve a cruzar la 50 o una vela cierra por completo bajo la EMA50.

## E2 · Retroceso a la zona de valor 20–50 (texto: "cae suavemente hasta la zona entre las EMAs y forma vela de rechazo")
- Tendencia ya establecida:
  - EMA20 > EMA50 durante ≥ 20 velas;
  - la EMA50 sube (más alta que hace 10 velas).
- El mínimo entra en la zona (≤ EMA20) y el cierre queda por encima de la EMA50. Si cierra bajo la EMA50, es "rompe con fuerza": no vale.
- Vela de rechazo, una de estas:
  - **envolvente alcista:** cuerpo verde que cubre el cuerpo rojo anterior;
  - **martillo:** mecha inferior ≥ 2 × el cuerpo y cierre en el tercio superior.
- Entrada al cierre de la vela de rechazo.
- SL: mínimo del retroceso − 0,1 ATR.
- Salida:
  - TP en el máximo anterior (el más alto de las 20 velas antes del retroceso). Si queda a menos de 1R, no se opera.
  - Si antes una vela cierra bajo la EMA50, se sale.

## E3 · Rebote en la EMA50 (texto: "toca la EMA sin cerrarla con fuerza, mechas de rechazo; evitar después del 3.º–4.º toque")
- El precio está por encima de la EMA50 y la EMA50 sube.
- Toque: mínimo ≤ EMA50 + 0,1 ATR, cierre por encima de la EMA50 y mecha inferior ≥ el cuerpo.
- Solo valen los toques 1.º, 2.º y 3.º desde que el precio cruzó por encima de la EMA50.
- Entrada al cierre.
- SL: mínimo de la mecha − 0,1 ATR.
- Salida: una vela cierra bajo la EMA50 con cuerpo ≥ 60 % de la vela.

## E4 · Triple EMA 9/21/50 en abanico + ruptura de pausa (texto: "las 3 ordenadas y abiertas en abanico, entrando tras un pequeño descanso")
- Orden: EMA9 > EMA21 > EMA50.
- Abanico abierto: (EMA9 − EMA50) ≥ 1 ATR y creciendo respecto a hace 5 velas.
- Pausa: 2 a 5 velas seguidas, cada una con un rango < 1 ATR, que cierran por encima de la EMA21.
- Entrada: la primera vela que cierra por encima del máximo de la pausa.
- SL: mínimo de la pausa − 0,1 ATR.
- Salida: la EMA9 cruza bajo la EMA21.
  - La "toma parcial" del texto no se puede hacer con lote 0,01.

## Revisión visual (paso 4b, a ciegas)
- 5 casos al azar de cada regla (semilla 20261218), cortados en la entrada.
- La dueña dice "sí / no" en cada caso. Si algún tipo saca menos de 4 de 5, se corrige la regla antes de medir.
- Los casos P1/P2 anteriores quedan **sustituidos** por estos:
  - P2 ≈ E2 (retroceso a la zona);
  - P1 (Holy Grail) tiene solo 43 señales en 6 años, demasiado pocas.

## Revisión visual v1 (Douglas en nombre de la dueña, a ciegas, 18-dic-2026) → correcciones v2
Resultado:
- E1: 0/5.
- E2: 2/5.
- E3: 2/5.
- E4: 2/5.

Fallo común: entrar persiguiendo (tras velas grandes y lejos de las EMAs) o con las EMAs planas o enredadas. Es lo contrario de las imágenes de la dueña, donde se entra cerca de la EMA, al empezar el movimiento y con mecha de rechazo.

**Correcciones v2** (se aplican antes de medir; lo demás no cambia):
- **E1:**
  - entrada con el cierre a ≤ 1 ATR de la EMA20;
  - SL ≤ 2 ATR (si no, no se opera);
  - ningún otro cruce 20/50 en las 30 velas anteriores.
  - Si en la v2 no llega a 4/5, se archiva.
- **E2:**
  - solo el 1.º o el 2.º retroceso a la zona desde el último cruce 20/50;
  - la EMA20 sigue subiendo ≥ 0,3 ATR en 5 velas.
- **E3:** la vela de toque tiene que cumplir las tres cosas:
  - mecha inferior ≥ 2 × el cuerpo;
  - cierre en el tercio superior;
  - vela verde para compra (roja para venta).
- **E4:**
  - vela de entrada con rango ≤ 1,5 ATR;
  - cierre a ≤ 1 ATR de la EMA9;
  - la EMA9 cruzó la EMA50 hace ≤ 30 velas, para entrar al inicio.

**Siguiente paso:** dibujar 5 casos nuevos por tipo (semilla 20261219) y hacer una segunda revisión a ciegas.

## Revisión visual v2 (Douglas, a ciegas, semilla 20261219) → los 4 se ARCHIVAN
- **E1:** 2/5, y además solo 8 señales en 6 años.
- **E2:** 3/5.
- **E3:** 0/5. La EMA50 "sube" pero sigue casi plana.
- **E4:** 2/5.

No hay tercera ronda, como se acordó. Ninguno se mide.

**Fallo que queda:** el filtro "a ≤ 1 ATR de la EMA" quita parte de la persecución, pero no evita entrar al final de un movimiento ni en lateral.

**Aviso:** el sí/no es de Douglas, en nombre de la dueña. Ella puede confirmar los 7 "sí". Rescatar alguna de estas reglas exigiría una idea nueva con su propio prerregistro.
