# REGISTRO — "3 o 4 velas del mismo color y viene el rechazo" (preregistro 0a3e0c6)

Preregistro: /home/user/terminal-ballena/investigacion/preregistro_velas_seguidas.md, commit 0a3e0c6,
sha256 005800d82ff04c27651bbcf6617a3cc2d14881176838fb5f11ee51ecc04a8674 (verificado al empezar).
Ejecuta: Aronson (datos). Fechas en UTC. No se toca el bot ni el repo.

## 2026-12-19 ~01:55 — Datos
- Se reutilizan los npz 1m de camino/trabajo/m1 (cargador camino/codigo/cargar.py: HistData bid EST fijo +5 h = UTC; Binance spot 1m, 224 zip con CHECKSUM verificados en el estudio del camino).
- Inventario por par y anio: res/inventario_datos.json (que zip se usa por par-anio y minutos por anio). Forex 2009 -> 13-nov-2026 21:58; USDMXN/USDZAR desde 14-nov-2010; cripto 17-ago-2017 -> 30-nov-2026.
- Huecos de origen: AUDJPY 2012 tiene solo 33.047 minutos (el zip de HistData esta casi vacio): esos dias caen por la regla de dia incompleto (no se rellenan). 2023 y 2026 algo menos de minutos en todos los pares (mismo tratamiento).
- Oro e indices FUERA, como dice el preregistro.

## 2026-12-19 02:02 — Prueba de humo (EURUSD, DECIDIR)
- 37 s por mercado. Recuentos, tipos de salida y costes razonables (1m: coste medio ~1,2 R en V1).

## 2026-12-19 02:03-02:08 — DECIDIR (26 mercados), log en trabajo/log_DECIDIR.txt

## Controles (DECIDIR)
- Mirada al futuro: 1.040 senales al azar (5 por mercado, tf y N), recalculadas con los datos CORTADOS al cierre de la vela de senal: color de las N velas, "exactamente N", ATR y SL (V2) identicos: 1040/1040.
- Velas agregadas con otro codigo (pandas): 208 velas por tf (3m, 5m, 15m): 624/624 identicas.
- Momentos al azar con codigo independiente (1 sorteo real por tf y N, desde la 1m cruda) frente a la base de los MISMOS estratos: diferencias de -0,05 a +0,07 puntos (todas < 1 error estandar). El codigo esta bien.
- PERO la regla literal "base 1 vs momentos al azar <= 0,3 puntos" NO se cumple en 1m: +0,36 (N=3) y +0,55 (N=4) puntos (3m +0,12/+0,19; 5m +0,07/+0,12; 15m +0,01/+0,01). Causa: la base 1 es por mercado y bloque entero, y los sorteos son por anio y bloque horario; en 1m la tasa de giro cambia mucho entre anios (2010-2011 muy distintos) y las rachas no se reparten igual que las velas. No es un fallo de codigo (lo prueba el control independiente). DESVIACION D1: se sigue, se declara, y se informa ademas "efecto frente al azar" (P - media de los sorteos) como columna informativa. Una lectura estricta del preregistro pararia aqui la P1; la P2 no usa la base 1.
- Revision visual 4b: hecha por Aronson (no por la duena; DESVIACION D2): 10 senales al azar de DECIDIR (1m x2, 3m x3, 5m x2, 15m x3), OHLC reconstruido con pandas desde la 1m cruda, en res/revision_visual_10casos.txt. Comprobado a mano en los 10: racha exactamente N (la vela N+1 hacia atras es de otro color o doji), entrada en la apertura de la vela siguiente, SL/TP a 1 ATR, salto del SL de la venta con el ask, SL en el mismo minuto, cierre forzoso 20:55, y neto en R recalculado a mano (+-0,002). En 4 casos el minuto del SL/TP se comprobo con un script aparte. 10/10 correctos.
- Spreads: NO revisados en MT5 (no hay acceso). Se usan los del preregistro §5 (DESVIACION D3).

## Resultado DECIDIR (res/DECIDIR_*.csv)
- P1: las 8 pasan (efecto +1,1 a +2,0 puntos, z 13-33, 25-26/26 mercados).
- P2: NINGUNA de las 48 pasa (todas con media neta negativa, de -0,29 a -14 R). Por tanto al EXAMEN no va ninguna combinacion de P2; solo se informaran sus numeros.

## 2026-12-19 02:12:51 — Congelado antes de abrir VALIDAR (sha_codigo_VALIDAR.txt)
```
d48ef1e26cf91baa8678beaad723f68cfc5da16435de6f262b580873174ea2c2  comun.py
e7f221cb04904b1f8896b71b1ec0eb78589b25caec1930f004bc0bba3de8c030  evaluar.py
e7fd65b6793d299c511619ab0d3af1cafc67ee00e871f9f47d914bdf34e0dabe  inventario.py
bfabf852c1b5378d4117749c8a2eb3ca84503c8a14f633ade4da73fb8a1e85c4  nucleo.py
fc7e268faf232f9d1c84f0ba4e439e1bc2bc92a85b28846822858ba79ae38c36  procesar.py
2d72ff04b2e0bdf17e20f7141905d7c2c3eed4d643388b88536973801e0b7893  revision_visual.py
3f1e19004476fae8d97a9ee941e51c5be408ae8f3766afa19e68e503727d04f3  veredicto.py
df75749cac9fdc9b2045d8476cbcba734c67bb5ca6a1ed4df643278ea45a9113  lanzar.sh
```
Unico cambio de codigo tras ver DECIDIR: se anadio la columna informativa efecto_vs_azar_pp (evaluar.py y veredicto.py); no cambia ningun criterio.

## Resultado VALIDAR (2026-12-19 02:13-02:18; res/VALIDAR_*.csv)
- P1: las 8 siguen (efecto +0,47 a +1,41 puntos, z 7-15, 22-26/26 mercados). Control azar vs base en VALIDAR: |dif| <= 0,05 puntos en las 8 (aqui SI se cumple el 0,3).
- P2: no habia supervivientes de DECIDIR; ademas las 48 vuelven a perder (-0,32 a -31 R). Al EXAMEN: 0 combinaciones P2.

## Congelado antes de abrir el EXAMEN
- Codigo sin cambios desde sha_codigo_VALIDAR.txt (sha256sum -c: 8/8 OK).
- Van al examen: P1 = las 8 (tf,N): (1,3) (1,4) (3,3) (3,4) (5,3) (5,4) (15,3) (15,4). P2 = ninguna (sus 48 se calculan solo como descripcion; no pueden "pasar").
- Marca antes de abrir: 2026-12-19T02:17:13Z

## 2026-12-19 02:17:13 UTC — EXAMEN abierto UNA vez (trabajo/EXAMEN_ABIERTO creado con O_EXCL, solo lectura; procesar.py rechaza una segunda pasada por mercado). Sin rescates.
- Codigo usado: el congelado (sha_codigo_VALIDAR.txt). Resultados: res/EXAMEN_p1.csv, res/EXAMEN_p2.csv, res/EXAMEN_curva_rachas.csv, res/EXAMEN_veredicto.json.
- P1 (las 8 en el examen): efecto +0,49 a +1,17 puntos, todas con p ~ 0 y 22-26/26 mercados.
  - 7 de 8 NO PASAN (criterio 1: efecto < 1,0 punto).
  - 15m N=4: PASA como DESCRIPTIVO (+1,17 puntos; 22/26 mercados; 3/4 anios; sin cripto +0,81; solo forex +0,81). NO lleva "la racha importa" (vs rachas de 3: +0,27 puntos, p = 0,13).
- P2: 0 combinaciones en el examen (ninguna paso DECIDIR). Las 48 pierden en el examen (-0,32 a -142 R por operacion); ninguna con coste doble > 0; 0/26 mercados positivos en todas.
- Exclusiones del examen: 41 senales por pico, 646.987 por dia incompleto (sobre todo 2023, con menos minutos en HistData).
- Limpieza de disco: borrados los pkl de DECIDIR y VALIDAR (se regeneran con el codigo congelado); se guardan los del EXAMEN (no se pueden regenerar sin reabrirlo).
