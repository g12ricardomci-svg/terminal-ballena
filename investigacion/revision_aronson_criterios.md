# Revisión de Aronson · criterios "inicio de tendencia"
17-dic-2026 · revisa `investigacion/criterios_duena.md` (borrador)
Esto NO es un backtest: no se ha mirado ni un resultado (ni R ni dinero).
Solo se han contado frecuencias.

## En corto
- Los 8 criterios se pueden escribir como reglas, menos el 8 y parte del 4 y del 7, que solo se saben después de entrar.
- Con los números de Graham, el patrón casi no sale: unas 5 veces al año por mercado en 30m. Son muy pocas para probarlo.
- El cuello de botella es "12 velas dentro de 2 ATR". Cambiarlo a 3 ATR multiplica los casos por 10.
  Es un precipicio, no un ajuste fino; hay que definir el rango de otra forma (punto 3).
- Antes de medir faltan 8 respuestas de la dueña (punto 5). Cada una lleva una opción por defecto.

## 1. Criterio por criterio
Ejemplo en compra; en venta es el espejo.
ATR = ATR(14) de velas ya cerradas.

**1. Pausa (rango).** Se puede convertir en regla.
Regla: N velas seguidas cuyo máximo menos su mínimo cabe en K × ATR.
El techo es el máximo de esas velas y el suelo, su mínimo.
Ambiguo:
- el ATR se mide dentro del propio rango, así que se encoge con él. Mejor medirlo justo antes de que empiece el rango;
- "donde mandaba el lado contrario": ¿hay que exigir que antes del rango hubiera una caída? Propuesta: no exigirlo en la v1 y solo apuntarlo.

**2. Barrido (opcional).** Se puede convertir en regla.
Regla: una vela de las 3 últimas del rango marca un mínimo por debajo del suelo (al menos 0,1 ATR) y cierra dentro del rango.
Ambiguo: si es opcional, no filtra nada. Propuesta: anotarlo como etiqueta ("con barrido" o "sin barrido") y compararlo después, ya prerregistrado.

**3. Ruptura con impulso.** Se puede convertir en regla.
Regla: de 1 a 4 velas seguidas del mismo color, con cuerpo de al menos el 60 % de la vela, recorren al menos 1,5 ATR desde la apertura de la primera, y la última CIERRA por encima del techo.
Ambiguo:
- "último máximo": en la v1 propongo usar solo el techo del rango, sin pivotes. Si se quieren pivotes: un máximo con 2 velas más bajas a cada lado, que se confirma 2 velas después;
- el volumen: en cripto solo hay volumen del exchange y en oro (PAXG) solo el del token. Propuesta: no usarlo en la v1.

**4. Aceptación.** Una parte se puede convertir en regla.
Antes de entrar: ninguna vela cierra otra vez dentro del rango entre la ruptura y la entrada.
Lo que pasa después de entrar ("no vuelve") no es una condición de entrada: lo cubre el SL.
Ambiguo: si cuenta el cierre o basta con la mecha. Propuesta: cuenta el cierre. Una mecha dentro está permitida, porque es el retroceso.

**5. Primer retroceso débil.** Se puede convertir en regla.
Regla: después del impulso, el precio retrocede al menos 0,25 ATR desde el máximo del impulso, sin pasar del 61,8 % del impulso ni tocar la mitad del rango.
"Origen del impulso" = la apertura de la primera vela del impulso.
Ambiguo:
- el mínimo de 0,25 ATR lo he puesto yo; sin él, cualquier vela cuenta como retroceso;
- cuánto se espera: propongo un máximo de 12 velas;
- "primer": solo una entrada por ruptura.

**6. Gatillo en el piso.** Se puede convertir en regla.
Regla: en las 3 últimas velas del retroceso, al menos 2 tienen la mecha de abajo igual o mayor que su cuerpo.
Se entra al CIERRE de la vela que completa la segunda mecha. No se espera a la vela grande de giro.
Ambiguo:
- ¿al cierre de esa vela o con una orden límite en el piso?
- ¿la última vela tiene que ser la del mínimo del retroceso?

**7. Trampas.**
- "No perseguir la primera vela": ya lo cumplen el 5 y el 6, porque nunca se entra en el impulso.
- "El primer retroceso asusta": no es una regla; lo cubre el SL.
- "Un sacudón en 1 o 5 min puede ser un retroceso de una tendencia mayor": hace falta elegir una temporalidad mayor. Es una pregunta para la dueña (P8).

**8. Máximos y mínimos crecientes.** No sirve como condición de entrada, porque solo se sabe después.
Cómo usarlo:
(a) como etiqueta en la revisión visual: "¿se confirmó?", para ver si la regla elige bien;
(b) opcional, como gestión: subir el SL bajo cada nuevo mínimo más alto. Esto cambia la salida, así que tiene que ir prerregistrado y nunca elegirse después de ver los números.

## 2. Entrada o después
| Se sabe al entrar (velas cerradas) | Solo se sabe después |
|---|---|
| 1 rango, 2 barrido, 3 ruptura | 4b "no vuelve" después de entrar |
| 4a sin cierre dentro antes de entrar | 8 máximos y mínimos crecientes |
| 5 retroceso, 6 mechas | si el barrido era un giro o solo liquidez |

Regla de oro: el código de entrada solo puede leer hasta la vela i. La entrada se hace en la apertura de la vela i+1.

## 3. Números de Graham: ¿son razonables?
Datos: KuCoin 5m, del 16-dic-2024 al 16-dic-2026 (2 años), resampleados a otras temporalidades.
Script: `scratchpad/aronson_crit/frecuencias.py` y `sens.py`.
Señales al año por mercado (todos los días):

| TF | BTC | ETH | Oro |
|---|---|---|---|
| 5m | 22 | 21 | 16 |
| 15m | 9 | 13 | 11 |
| 30m | 5 | 2 | 5 |
| 1h | 7 | 4 | 2 |
| 4h | 1 | 1 | 2 |

En 30m, los 3 mercados juntos dan unas 12 señales al año. Con 1 año para decidir y otro de examen, quedarían unas 12 operaciones en cada mitad: no se puede distinguir de la suerte.

Embudo en 30m (3 mercados, 2 años): 92 impulsos → 68 aceptados → 29 retrocesos débiles → 24 gatillos.
Lo que más recorta es el retroceso débil: la mitad de las rupturas aceptadas vuelven demasiado hondo.

Sensibilidad en 30m (señales al año en BTC / ETH / oro):
- tal cual: 5 / 2 / 5;
- rango de 8 velas: 30 / 32 / 37;
- rango de 20 velas: 0 / 0 / 0;
- rango de 3 ATR: 56 / 59 / 61;
- impulso de 1,0 ATR: 7 / 4 / 7;
- cuerpo del 50 %: 7 / 3 / 6;
- 1 sola mecha: 9 / 6 / 10;
- todo suelto: unas 165 (eso ya no es una "pausa").

Lectura:
- el impulso, el cuerpo y las mechas mueven poco la cuenta; son estables;
- el rango es un precipicio: con 2, 3 o 20 velas se pasa de 0 a 60 casos al año;
- "12 velas en 2 ATR" casi nunca ocurre porque 12 velas normales ya ocupan unos 3 o 4 ATR.

Propuesta (a confirmar por la dueña, decidida ANTES de ver resultados):
- rango = al menos 8 velas, con un ancho de 3 ATR como máximo;
- el ATR se mide en las 50 velas anteriores al rango.

Primero se fija esto con la revisión visual: ¿esos rangos son "pausas" para ella?
Prohibido ajustar el rango mirando ganancias.

## 4. Diez casos nuevos para la revisión visual (paso 4b)
- **Temporalidad:** empezar en 30m, porque es la del bot y sus 10 casos fueron en 30m. Debajo, una tira pequeña en 4h para el criterio 7.
- **Muestra:** 10 al azar con semilla fija, apuntada antes. 4 de BTC, 3 de ETH y 3 de oro; 5 compras y 5 ventas; solo de lunes a viernes.
- **Corte:** el gráfico acaba en la vela de entrada. No se ve el futuro ni se dice si ganó.
- **Contraste:** añadir 3 casos que la regla RECHAZA (rupturas sin retroceso débil), mezclados y sin decir cuáles son. Sirven para ver si ella también los rechaza.

Qué marcar en cada gráfico:
1. Rango: caja gris con el techo y el suelo.
2. Barrido: círculo naranja en la mecha que sale y vuelve (si lo hay).
3. Ruptura: línea vertical azul en la vela que cierra fuera.
4. Impulso: velas sombreadas y una flecha desde el origen.
5. Límites del retroceso: líneas finas en el 61,8 % y en la mitad del rango.
6. Mechas de rechazo: círculos amarillos.
7. ENTRADA: flecha azul en el cierre de la vela del gatillo.
8. SL: línea roja. TP 3R: línea punteada.
9. Pie del gráfico: "rango N velas / X ATR · impulso Y ATR · retroceso Z %".

Ella marca sí / no / dudo y por qué. Si menos de 7 de 10 son "sí", se corrige la regla y no se mide nada.

## 5. Preguntas mínimas para la dueña (con su opción por defecto)
1. **Temporalidad de entrada:** por defecto 30m.
2. **Mercados:** por defecto BTC, ETH y oro.
3. **Horario:** por defecto de lunes a viernes, todo el día, sin cripto en fin de semana.
4. **Pausa:** ¿cuántas velas como mínimo y qué ancho? Por defecto 8 velas y 3 ATR.
5. **Entrada:** ¿al cierre de la vela con la segunda mecha, o con una orden límite en el piso? Por defecto al cierre.
6. **SL:** ¿justo debajo del piso del retroceso? Por defecto el piso menos 0,1 ATR. TP 3R.
7. **Barrido:** ¿obligatorio? Por defecto no; solo se apunta.
8. **Tendencia mayor:** ¿se descarta si el 4h va en contra? Por defecto no se filtra en la v1; solo se apunta y se ve en el dibujo.

Los demás números (impulso de 1,5 ATR y 1 a 4 velas, cuerpo del 60 %, 61,8 %, 2 de 3 mechas, espera máxima de 12 velas) se quedan como los propuso Graham salvo que ella diga otra cosa.
Una vez fijados, no se tocan después de ver los resultados.
