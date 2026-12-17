# Memoria del equipo: ideas ya probadas con William

Base: Williams %R(14) 30m a favor de 4H + diario. Datos: 2 años de velas 5m reales de KuCoin (BTC, ETH, PAXG/oro) y Yahoo (60 días de 5m/15m, ~700 días de 1h). R con TP en el DOL salvo que se diga otra cosa.

| Idea (origen) | Resultado | Decisión |
|---|---|---|
| Tendencia 4H + diario | +0,61R (n=118) vs solo 4H +0,36R | ✅ En el bot (`TEND_DIARIO`) |
| Redondo rechazado (clase de números redondos) | Ayudante: +1,16R con (n=44) vs +0,28R sin; sola pierde | ✅ Marca 🔵 |
| Semáforo MA 10/20 (Qullamaggie) | +0,62R vs +0,61R | ❌ No suma |
| W/M (captura de BTC) | Dentro de William: +0,71R (n=72) vs +0,45R; sola +0,07R en 9 mercados | ✅ Marca 〰️ |
| Rescatar señales filtradas con ayudantes | Sin ganancia robusta | ❌ |
| 9 mercados nuevos | 60 días: +0,28R (n=21) | 🧪 Prueba silenciosa W30P |
| Calidad A/B/C (Fabio Valentini) | A +1,43R (n=80) · B +0,18R · C −0,09R | ✅ Riesgo 1 % / 0,5 % |
| Desviación MA25 (BNF) | Inconsistente | ❌ |
| Sesiones (NY / Londres) | NY +1,15R, pero BTC negativo | ❌ No se usa |
| Régimen ADX 4H (Andrea Cimi) | ADX < 20: −0,13R (n=31, pierde los 2 años) · 20–30 +0,80R · > 30 +0,95R | ✅ En el bot (`REGIMEN`, PR 256) |
| Engaño en 5m (scalping de Step Index) | Con engaño +0,25R (n=43) vs sin +1,47R | ❌ Empeora |
| Fibonacci del retroceso en H1 | Sin diferencia clara | ❌ |
| 3 tipos de rompimiento (Pau) | Respeta la estructura +0,98R (n=64) · falso rompimiento −0,55R (n=8) | ❌ Sin cambios (muestra pequeña) |
| Order block / origen del impulso (Pau) | No mejora: no llegó +0,93R · tocó +0,85R | ❌ |
| "Recovery" / promediar en contra | Prohibido por las reglas | ⛔ Nunca |
| Carrera contra el azar (2 años) | William +0,87R (n=87) vs azar con mismo terreno y gestión +0,69R (azar ≥ William 29 %); azar sin tendencia +0,21R | La ventaja está sobre todo en el terreno y la gestión |
| Examen sorpresa (18 mercados, 2-nov→17-dic-2026) | William +0,63R (n=19) vs azar +0,04R (azar ≥ William 8,7 %) | Pendiente de la auditoría de Prado |
| Gestión: breakeven 1R / 50 % en 1R / TP 2R (Aronson, prerregistrado) | Ninguna mejora: −0,38 a −0,43R vs DOL en los 2 años; breakeven año 2 = 0R | ❌ Se queda el TP en el DOL |

## Riesgo real con cuenta de $10 (lote mínimo 0,01; contratos estándar, SIN CONFIRMAR con Vantage)
SL típico de William en 30m (mediana de los últimos 60 días) → $ en juego con 0,01 lote:
Oro ≈ $22,6 · BTC ≈ $5,9 · NASDAQ ≈ $1,7 · GBP ≈ $1,4 · EUR ≈ $1,3 · AUD ≈ $1,1 · NZD ≈ $0,9 · S&P ≈ $0,3 · ETH ≈ $0,2.
Con $10, el 1 % son $0,10: solo ETH y S&P se acercan. Se comprueba con `herramientas/cuanto_arriesgar.py`.
