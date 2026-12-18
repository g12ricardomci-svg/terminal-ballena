# REGISTRO del estudio "camino hacia la liquidez" (preregistro 66fffdc, sha256 0f7136b2…5cf9)

Ejecuta: Aronson (datos). Fecha: 2026-12-18. Este REGISTRO vive en camino/ (no se toca el repo ni el bot).

## Datos
- Forex 24 pares, HistData 1m bid (EST fijo -> UTC +5 h), 2009 -> 13-nov-2026 (USDMXN/USDZAR desde 14-nov-2010).
- Cripto BTCUSDT/ETHUSDT spot 1m de data.binance.vision, ago-2017 -> nov-2026; 224 zip con CHECKSUM sha256 verificado (todos OK).
- Oro: FUERA (solo 2019-2024 en scratchpad/hd; el preregistro exige 2009-nov-2026 completo).

## Controles
- Control de las 500 zonas (semilla 20261218): 500/500 instantes identicos a mapa_liquidez.analizar(tf='1h'), 8.263 zonas comparadas (precio con tolerancia 1e-9 relativa, fuerza y tipos exactos, ATR y barridos exactos).
- Datos recortados (1.000 instantes, semilla 20261218): 1.000/1.000 con variables y zonas identicas (igualdad exacta).
- Etiquetas con codigo independiente (200 instantes): 200/200 identicas.

## Congelado antes de abrir VALIDAR (2026-12-18 22:37 UTC)
- sha256 de todo el codigo en camino/sha_codigo.txt. Ajustes de DECIDIR: el mas lento 241 s (< 2 h) -> sin muestreo de hora par.
- La depuracion previa se hizo en modo PRUEBA (CAMINO_PRUEBA=1), que solo lee filas de DECIDIR (2017-2018 hacen de 'VALIDAR', 2015-2016 de 'EXAMEN'). Ninguna fila real de VALIDAR ni de EXAMEN se leyo antes de este punto.

- 2026-12-18 22:47 UTC: N_reglas = 50892 (celdas 1 variable 160, celdas 2 variables 12563, x 4 objetivos). Contado antes de calcular resultados.

## Congelado antes de abrir el EXAMEN (2026-12-18 23:10 UTC)
- Codigo sin cambios desde sha_codigo.txt (verificado con sha256sum -c desde codigo/: 13 OK + mapa_liquidez.py OK; una primera comprobacion se lanzo por error desde otra carpeta y no leyo los ficheros).
- Modelos elegidos en VALIDAR: Y1 base_hgb vs ctx_hgb_d5_i200; Y2 base_logit vs ctx_hgb_d3_i200; Y3 base_hgb vs ctx_hgb_d5_i200. p*: O1 0,60; O2 0,50; O3 0,50 (O3 sin operaciones en VALIDAR con ningun p*). 10 reglas minadas al examen (las de mayor |z| en VALIDAR de 112 supervivientes). N_reglas 50.892; N_operables 19; N para DSR 50.932.
```
e37320a7e040345376342e03cb4635d82e5dbb1659fd612bbad2aca4913c6b17  trabajo/congelado.pkl
10cc957101c8e27683b6b9894e983535f7891bcf903192b50ea3493f08c42f85  trabajo/modelos_Y1.pkl
878e97a454a0bb91a02154e4f53086d51a8624c84b8e3efda0fcd9520bba9a63  trabajo/modelos_Y2.pkl
d546bdc665ff61e09a8f1443a881c369060545deac83d46d40d90124f5a49e20  trabajo/modelos_Y3.pkl
d56d8d08cc64b7be7215d523af8162feb25ee13cccbd1c134ef2c08e880c3d9c  trabajo/modelos_vY1.pkl
5f715d5839df47d31c75bb5b0eb742ca6f33ddad13a7aef2730efc4c1a297d93  trabajo/modelos_vY2.pkl
960fd35dce84b30c998ef10e0c7c3804f384ab15a8ab3067553a2d191ce5c7c3  trabajo/modelos_vY3.pkl
```

## EXAMEN abierto UNA vez: 2026-12-18 23:11:01 UTC (marca trabajo/EXAMEN_ABIERTO). Sin rescates.
Resultados en res/examen_*.csv y res/examen_resumen.json.
- Descriptivo (VALIDAR -> EXAMEN), mejora relativa de log-loss / dAUC:
  - Y1: 0,89 % / +0,001 -> 0,76 % / -0,000. NO PASA (c1 y c2).
  - Y2: 1,46 % / +0,024 -> 1,55 % / +0,021; ECE 0,010, pendiente 0,95; 26/26 mercados, 4/4 anios. PASA lo descriptivo.
    Con niveles vacios mejora igual (1,66 % / 1,65 %): es CONTEXTO, no liquidez.
  - Y3: 1,02 % / +0,060 -> 0,96 % (IC inf 0,70 %) / +0,054. NO PASA (c1 en el examen).
- Reglas minadas: 484 pasan DECIDIR, 112 pasan VALIDAR, 10 al examen (9 mantienen el signo). Ninguna operable.
- Operables: O1, O2, O3 y las 10 minadas: NINGUNA. Todas con media neta negativa (O1 -0,106 R; O2 -0,087 R; O3 1 operacion = sin veredicto).

## Desviaciones y definiciones operativas (no fijadas en el preregistro; se eligio lo mas conservador o literal)
Ver informe de Aronson (lista completa). Las principales: spreads sin revisar en MT5 (se usan los del preregistro);
corte 22:00 UTC inyectado en mapa_liquidez.clave_dia; N_reglas real 50.892 (terciles degenerados) en vez de ~58.000;
la mineria usa la base elegida en VALIDAR (predicha en DECIDIR); niveles vacios solo con base + configuracion elegida.
