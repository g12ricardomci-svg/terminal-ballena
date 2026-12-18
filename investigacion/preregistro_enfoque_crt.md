# Preregistro: el "enfoque" y los modelos CRT en diario (vídeo de Sebas, 18-dic-2026)

Escrito ANTES de mirar ningún dato. Una sola pasada; sin rescates con filtros.

## Qué afirma el vídeo
1. **Modelo de continuación:** si la vela diaria cierra por encima del máximo de la anterior, al día siguiente el precio va más arriba. Sebas dice que se cumple "un 72 %".
2. **Modelo de reversión:** se cumple poco "en la mitad de la nada". Funciona cuando el precio acaba de completar un objetivo importante.
3. **Enfoque:** el precio va a romper lo que tiene a la izquierda. Se compra en mínimos y se vende en máximos a favor de ese enfoque; no se intenta frenar el precio.

## Datos
- Yahoo diario, 9 mercados: oro, BTC, ETH, S&P, Nasdaq, EUR, GBP, AUD y NZD. Ya descargados.
- Decidir: 2019-01 → 2024-11. Examen: 2024-12 → 2026-12.

## Definiciones (t = día de la señal)
- **C+ (continuación alcista):** el cierre de t está por encima del máximo de t−1. Acierto: el máximo de t+1 supera el máximo de t.
- **C− (continuación bajista):** el espejo.
- **Tasa base:** la frecuencia con que el máximo de t+1 supera el máximo de t, sea cual sea el día (y el espejo). La ventaja está en la diferencia con la base, no en el 72 %.
- **R+ (reversión bajista CRT):** el máximo de t supera el máximo de t−1 y el cierre de t queda por debajo del máximo de t−1. Acierto: t+1 toca el mínimo de t−1, es decir, completa el rango.
- **R−:** el espejo.
- **Contexto de la reversión:**
  - "Objetivo completado": t barrió el máximo de 20 días, o el mínimo en R−.
  - "Mitad de la nada": no lo barrió.

## Prueba operable (para saber si da dinero, no solo aciertos)
- **Continuación:** entrar en la apertura de t+1 a favor de la señal y salir en el cierre de t+1. El resultado se mide en ATR14 diario, restando el spread doble y el swap de una noche.
- **Reversión:** entrar en la apertura de t+1 en contra del barrido y salir en el cierre de t+1. Misma medida.
- **Rival aleatorio:** 1000 barajados del lado (largo o corto) en los mismos días. Se pide p ≥ 99 (corregido por 4 pruebas: C+, C−, R+ y R−).

## Criterios para pasar (todos)
1. La tasa de acierto supera a la base por ≥ 5 puntos en decidir y en examen.
2. La media neta es > 0 con el doble de spread, en decidir y en examen.
3. Al menos 6 de 9 mercados son positivos, y al menos 4 de 6 años.
4. Sin las 5 mejores operaciones, la media sigue > 0.
5. Para la reversión, además: "objetivo completado" > "mitad de la nada".

Si nada pasa, la idea del "enfoque" se queda como forma de LEER el gráfico (cuaderno de lecturas) y no como regla.
