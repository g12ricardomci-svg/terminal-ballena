# Prerregistro · "Retroceso con poco volumen" (captura de order flow, 17-dic-2026)
Escrito ANTES de medir. Idea: el retroceso hacia el extremo del %R hecho con POCO volumen = no hay oferta/demanda real
en contra → la tendencia sigue (Wyckoff). Datos con volumen real: KuCoin 5m BTC y ETH (2 años); PAXG se informa
aparte (su volumen es del token, no del oro); Yahoo futuros S&P/Nasdaq/Dow/Russell (desde 2-nov). Forex sin volumen.
Medida: ratio = volumen medio (30m) de las 6 velas que acaban en la vela del toque / volumen medio de las 12 velas
anteriores (el impulso). "Poco volumen" = ratio < 1.
Conjuntos: (1) William tal cual en el bot; (2) presente puro (más operaciones, misma entrada).
Sin cripto de fin de semana. Corte decide/examen = 2026-02-06.
Aprueba como marca de calidad solo si en el conjunto (2): media R con ratio < 1 supera a ratio ≥ 1 en decide Y examen,
y le gana al azar (mismo nº de ops quitadas al azar, 2000 veces, percentil ≥ 90) en las dos mitades. William (1) se
informa como dato (pocas ops). Si no pasa: no entra al bot.

## Parte 2 · Delta (order flow real de Binance), escrito ANTES de descargar
Datos: data.binance.vision, velas de 5m BTCUSDT y ETHUSDT (columna taker buy volume). Delta = compras agresivas −
ventas agresivas. Para cada toque de William/presente puro (mismas ops de KuCoin, mismas horas):
fuerza del retroceso = −dirección × delta de las 6 velas de 30m hasta el toque / su volumen
(positivo = los agresores empujan el retroceso contra la tendencia).
"Retroceso sin agresores" = fuerza ≤ 0. Mismo criterio que la parte 1 (presente puro: mejor en decide Y examen y
percentil ≥ 90 contra el azar en las dos mitades). Sin fin de semana.
