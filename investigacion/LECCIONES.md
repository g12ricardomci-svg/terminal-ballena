# Lecciones aprendidas (lo que el mercado nos ha enseñado)

Este archivo no guarda números sueltos: guarda **por qué** pasaron las cosas, como un cuaderno de trader.
Cada lección dice de dónde salió. Si una lección deja de cumplirse, se tacha y se explica; no se borra.

## Sobre entrar
1. **No perseguir.** Casi todas las reglas que fallaron entraban tarde, con la vela grande ya hecha, o en un lateral.
   La buena entrada se ve "aburrida": precio de vuelta a la zona, una mecha que rechaza y el riesgo pequeño.
   (Casos William, E1–E4, revisión visual de Douglas.)
2. **La tendencia nace abajo, no arriba.** La dueña lo marcó en los 10 casos: la entrada correcta es en el suelo, con mechas de rechazo, no cuando ya todos la ven.
3. **Las imágenes de los tutoriales se eligen después.** Muestran el caso perfecto. Con todas las señales, sin escoger, la mayoría salen feas. (Revisión v1/v2 de las 4 entradas EMA.)
4. **Una EMA sola no es una estrategia.** No hay "mejor EMA del mundo". Los bancos la usan como referencia de dónde está el valor, no como gatillo. (Murphy.)

## Sobre el coste y el tamaño
5. **En marcos cortos el spread manda.** En forex 5m/3m, con un SL de 1,5 ATR, el spread se lleva del 43 al 108 % del riesgo. En 4H, del 1 al 8 %.
   Con cuenta pequeña, marco más alto = menos coste. (Escaneo 18-dic.)
6. **La cuenta de 10 $ limita los mercados.** Solo conviene donde 1R a 0,01 lote cuesta ≤ 0,50 $ (S&P, ETH). En oro y BTC, 1R sale muy grande. (Douglas.)
7. **El swap se come las tendencias lentas.** En diario, lo que ganaba era casi siempre cripto subiendo; el swap borraba el resto. (Diario B1/B2.)

## Sobre el contexto (lo que una regla fija no ve)
8. **El mismo patrón no vale lo mismo en todo momento.** Una mecha de rechazo dentro de la zona y a favor del diario no es igual que la misma mecha contra el diario, en un lateral o antes de una noticia fuerte.
   Las reglas fijas lo trataban igual, y por eso se diluían.
9. **El retroceso no ha terminado hasta que gira.** Estar en la zona no basta. EUR, AUD y NZD estaban en zona 4H pero seguían subiendo en 1H: hay que esperar la vela de giro. (Escaneo 18-dic.)
10. **Los vendedores muestran simulaciones, no historial.** OrionONE: "historial auditado" = PDF de backtesting simulado sin lista de operaciones. Desconfiar de curvas bonitas sin operaciones reales.

## Sobre aprender
11. **Lo que no se apunta antes, no enseña.** Si escribo la lectura después de ver el resultado, me engaño. Por eso cada lectura se escribe ANTES, con el motivo, y se califica DESPUÉS.
12. **Equivocarse es dato, no fracaso.** Cada lectura fallada debe dejar una frase en este archivo.

## Del vídeo de Sebas ("enfoque del precio", 18-dic-2026) — para LEER, no son reglas medidas
13. **Primero el enfoque, después todo lo demás.** Pregunta n.º 1: ¿qué está haciendo el precio AHORA y qué quiere romper a la izquierda? Ese es el DOL. Rangos, bloques y FVG van después y solo a favor.
14. **No frenar el precio.** Cuando "se derrite" a través de las zonas, no hay que buscar dónde parará. Las pérdidas vienen de intentar adivinar el giro (igual que la lección 1).
15. **A favor del enfoque, compra mínimos y vende máximos.** En bajada, se vende cuando el precio sube a un máximo y lo rechaza, nunca en el mínimo. Encaja con lo que se espera hoy en ETH y EUR: rebote y luego giro.
16. ~~**La reversión solo vale cuando se ha completado un objetivo grande**~~ → **MEDIDO Y DESMENTIDO (18-dic, auditado por Prado).** En diario, el barrido con cierre de vuelta dentro NO acierta más que la base: R+ queda igual y R− entre 7 y 10 puntos peor (sin el forex roto de Yahoo). Con un objetivo de 20 días ya completado acierta casi siempre MENOS, excepto R+ en el examen. Apostar al giro en diario no da ventaja.
17. **Cambiar el chip como un camaleón.** Si el precio rompe el nivel que debía sostener la idea, la idea murió: no hay que casarse con la dirección. Por eso cada lectura del cuaderno lleva su nivel de invalidación.
18. **Saber qué se hace:** day trading o swing. La temporalidad mayor puede tener razón y aun así el día ir en contra.
19. ~~El enfoque sí tiene base como dirección~~ → **corregido por Prado.** Superar el máximo de ayer tras un cierre por encima pasa un ~65–70 %, pero casi todo es porque el cierre quedó pegado al máximo: frente a días a la misma distancia, solo ~3 puntos más. El cierre de t+1 no va más a favor que en cualquier día (51 frente a 53 %). El enfoque sirve para LEER el gráfico, no para elegir el lado. (preregistro_enfoque_crt.md)

20. **Revisar los datos antes que las ideas.** En Yahoo, el cierre diario de forex es una foto de las 00 UTC (≈ la apertura); máximos y mínimos sí son buenos. Para forex en diario, usar HistData. (Prado, 18-dic.)

## De 10 años de mercado (2016–2022, descriptivo, sin probar) — Aronson-B y Murphy
21. **La volatilidad llega en rachas.** (Examen 2023–26: se confirma en oro, BTC, S&P, Nasdaq y EUR; no en los demás.) Tras un día enorme vienen más días grandes: ojo con el tamaño. (Robusta en 9 de 9.)
22. **Los retrocesos miden unos 5 ATR, ¾ del impulso.** (CONFIRMADA en el examen 2023–26: mediana 5,2 ATR, 1 de cada 3 rompe el impulso.) Un SL de 1–1,5 ATR en diario queda dentro del ruido normal.
23. **El cruce de EMAs lentas es una moneda al aire el primer mes.** Llega tarde (igual que la lección 1).
24. **Los suelos nacen rápido y con miedo; los techos, despacio y en calma.** Suelen coincidir con un banco central (QE de mar-2020).
25. **En el pánico todo cae junto, y la primera reacción a una gran noticia suele darse la vuelta.** (Murphy: COVID, Trump 2016, Ucrania.)
26. **El mapa de liquidez dice dónde están los stops, no adónde irá el precio.** (Medido y auditado el 18-dic: el imán se toca igual o menos que un nivel vacío a la misma distancia; el mayor se toca primero solo +2 pt más de lo que explican las distancias; operarlo pierde tras costes.) Lo probado (Osler) es que al romper un cúmulo de stops el movimiento se ACELERA unas horas: es continuación, no giro. Los mapas de calor de cripto son estimaciones de modelos cerrados. (Murphy, 18-dic.)
27. **Las "sospechas" de calendario eran ruido.** Viernes vendedor en forex y septiembre negativo: tachadas en el examen 2023–26. Entrar a favor tras un retroceso de 3 ATR tampoco supera al azar.
28. **El "Gran Ciclo" de Dalio es el telón de fondo, no el gatillo.** Explica por qué los bancos centrales compran oro y por qué preocupa la deuda, pero no dice nada de los próximos 15 minutos ni de esta semana. El mercado puede ir en contra de una tesis de décadas mucho más tiempo del que aguanta una cuenta pequeña. (Murphy, 18-dic.)
29. **Una ventaja "demasiado buena" (p = 0,0000 en todos lados) puede ser un fallo de datos.** X1 parecía validada en 17 pares, pero el cierre de Yahoo era el del día anterior y la regla miraba al futuro. Antes de creer un resultado, se comprueba la fuente con otra independiente (HistData). (18-dic.)
30. **La liquidez marca el DÓNDE, no el CAMINO.** En 2,3 millones de momentos (24 pares + BTC/ETH, 2010-2026) y 50.892 reglas: qué lado toca primero y si va directo o con retroceso no se predicen mejor que con la distancia. Si barre-y-vuelve o rompe se predice un poco mejor (≈1,5 %), pero igual con niveles al azar: es contexto (compresión, ATR, rango de Asia), no "liquidez". Ninguna forma de operarlo paga el spread (−0,03 a −0,26 R).
31. **"Tras 3-4 velas del mismo color viene el rechazo": existe, pero es diminuto.** La contraria sale ~51-52 de cada 100 frente a 50-51 normal (solo 15m con 4 velas pasa el listón descriptivo). Antes de costes da +0,01 a +0,05 R; el spread de Vantage cuesta 0,5-2,7 R. Las 48 formas de operarlo pierden en todos los años y mercados, a favor y en contra. Ni como binaria llega al 52,6 % necesario.
32. **Una regla por régimen tampoco salva el coste.** Tendencia (ruptura 4H) y rango (vuelta a la media) no ganan ni antes de costes; compresión+NR7 gana +0,05 R bruto y el spread (~0,09 R) se lo come. Operar "dentro de su régimen" no mejora frente a fuera. El embudo dice: código y datos bien (E0 9/9, truncado 1000/1000); el cuello es MERCADO + COSTE. Además, con $10 el lote 0,01 en 4H forex ya arriesga 3-4 $ por operación: la cuenta es demasiado pequeña para stops de 4H.
33. **"Indecisión → fuerza → continuidad" no continúa.** Tras una vela de fuerza, la siguiente se da un poco la VUELTA (−0,04 a −0,08 ATR en 5m/15m), con o sin indecisión antes: la indecisión no añade nada. Las 16 formas de operarlo pierden (−0,09 R en 4H a −0,57 R en 5m). Coincide con la lección 31: en velas cortas hay un pequeño rebote, no continuidad, y el spread se lo come.
34. **Puntuar por separado la dirección y el gatillo.** Lectura 1, ETH: la dirección bajista falló (+9,1 % en 24 h), pero el gatillo (rebote con rechazo en 1H) no salió y evitó la entrada perdedora. Un gatillo que no sale también vale: protege cuando la lectura está equivocada.
