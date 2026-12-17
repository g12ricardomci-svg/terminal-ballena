# Prerregistro · "Entrar al INICIO de la tendencia" (regla v1) · EXAMEN ÚNICO
Escrito el 17-dic-2026 por Aronson, ANTES de descargar o mirar los datos del examen.
Prado audita después. Aronson no valida su propio resultado.

## Regla (congelada)
- Código: `scratchpad/aronson_crit/regla_v1.py`
- sha256: `7c00255ecb74950509dafe56693e6827079d7e2e5148a2a77a825cf83b4eefa8`
- Revisión visual (enseñanza, KuCoin dic-2024 → dic-2026): la dueña marcó buenos 10 de 10 aceptados.
  La regla no se afloja aunque también le gustaran los 3 rechazados.
- Resumen (en compra; la venta es el espejo):
  1. **Pausa:** 8 velas de 30m que caben en ≤ 3 ATR50 (el ATR50 se mide antes del rango).
  2. **Ruptura con impulso:** 1–4 velas del mismo color, con cuerpo ≥ 60 % y recorrido ≥ 1,5 ATR14; la última cierra fuera del rango.
  3. **Aceptación:** ningún cierre vuelve dentro del rango.
  4. **Retroceso débil:** desde el último extremo, entre 0,25 ATR y el 61,8 % del impulso, sin tocar la mitad del rango; dura ≤ 12 velas.
  5. **Gatillo:** 2 de las 3 últimas velas del retroceso con mecha hacia el extremo ≥ cuerpo.
  6. El barrido y la tendencia de 4h solo se anotan; no filtran.
- Temporalidad 30m. Velas cerradas en todo momento.

## Gestión (fijada ahora)
- **Entrada:** al CIERRE de la 2.ª vela con mecha (en cripto continuo es la apertura de la vela siguiente).
  La simulación empieza en la primera vela de 5m posterior a ese cierre.
- **Precio de entrada:** cierre + spread en la dirección de la operación.
- **SL:** el de la regla (piso del retroceso − 0,1 ATR14). Si con el spread queda a < 0,5 ATR14 de la entrada, se pone a 0,5 ATR14.
- **TP:** 3R. Si el SL y el TP caen en la misma vela de 5m, cuenta el SL (lo conservador).
- **Salida por tiempo:** 4 días (1.152 velas de 5m), al cierre. Igual que el resto del equipo.
- **Una posición a la vez por mercado:** las señales con otra posición abierta en el mismo mercado se saltan.
- **Solo lunes a viernes:** la vela de entrada tiene que ser de lunes a viernes (UTC). Una posición abierta sí puede seguir durante el fin de semana.

## Costes
- Spread del equipo (`wp.SP`): BTC 20 $, ETH 1,5 $ y oro 0,25 $.
- Problema: en 2019 los precios eran muy distintos a los de hoy, así que un spread fijo en $ deformaría la prueba.
- Decisión: el spread se escala al precio. Referencia = último cierre de los datos del equipo (16-dic-2026):
  - BTC 20 / 43.970 = **0,0455 %**;
  - ETH 1,5 / 1.350 = **0,111 %**;
  - PAXG (= oro) 0,25 / 3.703 = **0,00675 %**.
- El spread fijo de `wp.SP` se informa aparte, solo como dato.
- "Spread doble" = el doble del spread proporcional.

## Datos del examen (nunca usados)
- Binance spot 5m (data.binance.vision, archivos mensuales), pasados a 30m (a la izquierda, cerrado por la izquierda):
  - BTCUSDT y ETHUSDT, de ene-2019 a nov-2024;
  - PAXGUSDT, desde el primer mes que exista en Binance hasta nov-2024. Es inédito: en la enseñanza se usó PAXG de KuCoin de dic-2024 a dic-2026.
- PAXG sigue el horario del XAU: no hay entradas del viernes desde las 21:00 UTC, ni el sábado, ni el domingo antes de las 22:00 UTC.
  En la práctica, como ya solo se entra de lunes a viernes, lo único que añade es: sin entradas el viernes desde las 21:00 UTC.

## Rivales (semilla 20261217, 1.000 sorteos)
- **Rival A:** por cada operación real, la misma ruptura, mercado y dirección.
  - La entrada se sortea en una vela de 30m entre el final del impulso + 1 y el final del impulso + 12, al cierre más el spread.
  - El SL va a la misma distancia en ATR14 que en la operación real (con el ATR de la vela sorteada). TP 3R y la misma salida por tiempo.
- **Rival B:** por cada operación real, una vela de 30m al azar del mismo día UTC, del mismo mercado y en la misma dirección, sin ruptura.
  - Mismo SL en ATR, TP 3R y la misma salida por tiempo.
- **Percentil** = % de sorteos cuya media en R es menor que la media real.

## Criterio de aprobado (TODOS a la vez)
1. Percentil ≥ 99 frente al Rival A.
2. Media > 0 con spread doble.
3. Media > 0 en BTC y en ETH por separado.
4. Media > 0 en al menos 4 de los 6 años (2019–2024).
   (Para el veredicto de cripto cuentan BTC y ETH, como pedía Prado. PAXG se juzga en el grupo "oro", junto con el XAU de la parte 2.)
5. Media > 0 quitando las 5 mejores operaciones.
6. n ≥ 100. Si no llega: "sin veredicto", no "aprobado".

Si suspende, se archiva. No se rescata con filtros nuevos.

## Parte 2 · forex e índices (añadida antes de mirar ningún dato, a petición de la dueña: "todos los mercados que usamos")
- **Mercados:** EUR/USD, GBP/USD, AUD/USD, NZD/USD, XAU/USD (oro de verdad), S&P 500 y Nasdaq 100.
- **Datos:** Dukascopy, velas de 1 minuto, de ene-2019 a nov-2024, pasadas a 30m. Solo se descargan cuando Graham confirme el permiso del host.
- **Regla, gestión, rivales y semilla:** los mismos de arriba. Las entradas, solo de lunes a viernes.
  - El XAU sigue además su horario (sin entradas del viernes desde las 21:00 UTC).
  - En los índices, las velas sin negociación no existen; la regla cuenta velas, no horas.
- **Costes:**
  - forex con el spread fijo de `wp.SP`: EUR 0,00012, GBP 0,00016, AUD 0,00015 y NZD 0,00018;
  - oro e índices escalados al precio: XAU 0,25 / 3.703 = 0,00675 %, S&P 500 0,6 / 7.097 = 0,00845 % y NASDAQ 100 1,5 / 26.490 = 0,00566 % (referencia: los datos del equipo del 15-dic-2026).
- **Criterio:** el mismo de Prado, aplicado por grupo y en total.
  - Grupos: forex (4 pares), índices (2), oro (XAU + PAXG) y cripto (BTC + ETH).
  - Un grupo aprueba si cumple TODO:
    - p ≥ 99 frente al Rival A;
    - media > 0 con spread doble;
    - media > 0 en cada mercado del grupo (en forex basta con 3 de 4);
    - media > 0 en ≥ 4 de los 6 años;
    - media > 0 sin las 5 mejores;
    - n ≥ 100 (si no llega: "sin veredicto").
  - Total (los 9 mercados): las mismas condiciones, con "media > 0 en al menos 6 de los 9 mercados".
- Un grupo que suspende se archiva; no se rescata con filtros.

### Cambio de fuente, parte 2 (17-dic-2026, antes de ver ningún resultado)
- **Motivo:** Dukascopy rechazó casi todas las descargas (error 429), así que no se pudo usar.
- **Nueva fuente:** HistData (www.histdata.com), velas de 1 minuto con precio BID, en hora EST fija (UTC−5).
  - Se pasan a UTC sumando 5 horas.
  - Se agrupan en velas de 5 minutos para simular la salida y de 30 minutos para la regla.
  - Periodo: de ene-2019 a nov-2024.
- **Mercados:** EURUSD, GBPUSD, AUDUSD, NZDUSD, XAUUSD, SPXUSD (S&P 500) y NSXUSD (Nasdaq 100).
- **Lo que no cambia:** la regla, los costes, los rivales, la semilla y el criterio.
- **Rival B:** queda fuera porque Prado lo declaró no válido.
- **Valor de 0,01 lote** (`VALOR_001` de williams.py): forex 1.000, XAU 1 e índices 0,01.

## Sensibilidad (solo dato, nunca para elegir)
Seis variantes, de una en una, sin cambiar el código (solo el diccionario P):
- rango 2,5 y 3,5 ATR;
- impulso 1,25 y 1,75 ATR;
- retroceso 50 % y 78,6 %.

## Además se informa
- Pares BTC/ETH que entran a la misma hora (el n real es menor).
- Comprobación de recorte en una muestra de las señales del examen.
- La banda de la suerte (`herramientas/cuanto_arriesgar.py`).
- Dinero por pérdida con 0,01 lote (`VALOR_001`: BTC 0,01 y ETH 0,01 por punto) para la cuenta de 10 $ con tope de 5 $.

## Apuesta de Aronson (antes de ver)
Creo que NO pasará el p99 frente al Rival A: la mayoría de las ideas de hoy quedaron entre p50 y p90.
Si pasa algo, espero que sea una media ligeramente positiva y no distinguible del Rival A.
