# Lectura con contexto: cómo aprende el equipo (propuesta, pendiente del sí de la dueña)

Objetivo: leer el mercado como un trader, con todo el contexto, y aprender de cada acierto y cada error. No como una regla fija.

## Qué mira cada lectura (de lo grande a lo pequeño)
1. **Panorama:** tendencia diaria y semanal; dónde está el precio respecto a máximos y mínimos importantes.
2. **Liquidez / DOL:** dónde están los stops (máximos y mínimos iguales, máximo y mínimo del día y de la semana anteriores). Hacia dónde "quiere ir" el precio.
3. **Zona de valor:** EMA 20–50 en 4H, usada como referencia y no como gatillo.
4. **Momento:** sesión (Asia, Londres, Nueva York) y noticias del día (calendario: Fed, empleo, IPC).
5. **Gatillo:** vela de giro o rechazo en 4H o 1H, dentro de la zona y a favor del panorama.
6. **Riesgo:** SL con ATR, 1R en $ a 0,01 lote y spread en R. Si no cabe en la cuenta, no se opera.

## Cómo se aprende (cuaderno)
- **Antes:** la lectura se escribe con su motivo ("espero bajada en EUR porque…") y con lo que la invalidaría.
- **Después:** se califica a las 24 h y a las 72 h: acertó, falló o no se activó.
- **Lección:** cada fallo deja una frase en `LECCIONES.md`. Cada 20 lecturas, Prado revisa si las lecturas "con contexto" aciertan más que las simples. Así sabemos si el contexto ayuda de verdad.

## Quién hace qué
- **Murphy:** contexto (calendario, noticias, sentimiento).
- **Aronson:** datos y gráfico.
- **Douglas:** riesgo y lectura visual.
- **Prado:** auditar el cuaderno.
- **Graham:** coordinar y guardar.

Sin tocar el bot ni el dinero real.

## Automatizado (pedido de la dueña, 18-dic-2026: "automatiza el aprendizaje")
Tarea programada "Aprendizaje diario de la jefa", de lunes a viernes a las 7:17, hora de Colombia:
1. Califica las lecturas vencidas (24 h / 72 h) y apunta las lecciones.
2. Nueva lectura con contexto (Murphy + Aronson), escrita ANTES del resultado.
3. Cada 20 lecturas calificadas, auditoría de Prado: ¿se acierta más que el azar?
4. Guarda en el repo e informa a la dueña.

No toca el bot, no manda Telegram y no implementa nada sin su sí.

## Mapa de liquidez (18-dic-2026, "conecta el mapa para todos los mercados")
`python3 mapa_liquidez.py` imprime por mercado las zonas de stops arriba y abajo, con su fuerza (1–3) y lo barrido en 24 h:
- máximo y mínimo de ayer y de la semana anterior;
- máximo y mínimo de las sesiones de Asia y Londres;
- máximos y mínimos iguales (EQH/EQL) en 1H y 4H;
- números redondos.

Funciona en los 9 mercados, forex incluido. Para BTC y ETH tiene una capa de liquidaciones estimadas con fapi.binance.com, que hoy da HTTP 451 desde aquí (Binance bloquea la ubicación); si falla, sigue sin ella. Se usa en la lectura diaria. Es un mapa para leer, no una señal (lección 26).
