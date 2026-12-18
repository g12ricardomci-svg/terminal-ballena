# Auditoría Prado — "camino hacia la liquidez" (18-dic-2026)
Código propio: a1_etiquetas_vars.py, a1b_y2.py, a2_o1.py, a3_o3_y2.py. Salidas: a1_*.csv, a1y2_*.csv, a2_*, *.log.

1. Mirada al futuro: 780 instantes (11 mercados; 660 del examen, 120 de VALIDAR; una tanda dirigida a eventos Y2) rehechos desde el 1m.
   Variables con datos cortados en el cierre (P0, ATR diario, mom1/4/24, compresión, vela, pos_día, hora, vol1H, volD, tend1D_20): 780/780.
   Zonas A y B con mapa_liquidez.analizar sobre 1H remuestreado por mí: 780/780. Y1, Y3_A, Y3_B, Y2_A, Y2_B: 780/780 (≈530 eventos Y2).
2. Examen una vez: sha256 del código 14/14 OK; ficheros de código anteriores a la congelación (último 22:05 < 22:37); hashes de modelos y congelado.pkl = REGISTRO;
   marca EXAMEN_ABIERTO 23:11:01 y examen.log con una sola pasada; el modo PRUEBA solo lee DECIDIR.
3. O1 recalculado con simulador propio (6 mercados, 20.688 operaciones): idéntico (−0,0912 R en ambos; máx. dif. por operación 0,0002 R).
   Sin costes: ≈0,00 R → la pérdida es el coste; no hay ventaja antes de costes.
4. O3: la clase "retroceso" es el 3 % de los casos; P(retroceso) máx. 0,498 en VALIDAR → 0 operaciones por diseño (umbral 0,50 inalcanzable), no bug. Fallo del preregistro (mío).
5. Y2: toda la mejora viene de predecir "indefinido" (si el precio se mueve ±0,5 ATR en 24 h = volatilidad): +2,9 %.
   En la dirección (barre y vuelve vs rompe) la mejora es 0,01 % en el examen (AUC 0,521 vs 0,501). Con niveles vacíos, igual.
   → Y2 no es "camino" ni liquidez: es un pronóstico de volatilidad.
Veredicto: se mantiene. Ninguna operable; Y2 solo descriptivo, no atribuible a la liquidez y ni siquiera a la dirección.
