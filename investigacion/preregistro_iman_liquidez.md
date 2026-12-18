# Preregistro: "el precio siempre va a la liquidez" (Alex Plaza / Sterling Terminal), 18-dic-2026

Escrito ANTES de mirar datos.

## Lo que se afirma
Alex Plaza (Sterling Terminal) hace scalping con un mapa de liquidaciones de BTC. Afirma que "el precio siempre va allá porque el mercado se mueve por liquidez". Su terminal marca un "IMÁN ARRIBA" y un "IMÁN ABAJO".
- **Ejemplo de la captura:** BTC a 45.114; imán arriba en 45.650 (+1,19 %); imán abajo en 43.700.

## Lo que medimos
No tenemos su modelo, que es cerrado. Construimos el nuestro con datos públicos: Binance futures `metrics` de BTCUSDT (interés abierto cada 5 min) y velas de 5m.

**Mapa propio:**
- Cada aumento del interés abierto en 5 min se reparte entre largos y cortos según el ratio largo/cortos de cuentas.
- Se coloca en sus precios de liquidación para 10x, 25x, 50x y 100x, con peso igual.
- Se acumula 24 h; lo que el precio ya cruzó se borra.
- **Imán arriba / abajo** = el cúmulo mayor por encima / por debajo, dentro de ±3 %.

**Pruebas** (cada 1 h, sin solaparse; horizonte de 24 h):
- **P1, "siempre va allá":** % de veces que se toca el imán mayor, frente a la tasa base = % de veces que se toca un nivel sin cúmulo a la MISMA distancia, en el mismo instante y lado.
- **P2, dirección:** % de veces que el primer imán tocado es el MAYOR de los dos, frente al 50 % y frente a la tasa base de "el nivel más cercano se toca primero" a esa misma distancia.
- **P3, scalping operable:** entrar hacia el imán mayor con TP en el imán y SL en la distancia simétrica al otro lado, y salir a las 24 h si no toca ninguno. Costes: spread BTC de Vantage (20 $) más 0,02 % de deslizamiento.

## Períodos
- Aprender / decidir: 2020-09 → 2023-12.
- Examen: 2024-01 → 2026-11.

## Criterios para pasar (todos, en los dos períodos)
- **P1:** al menos +10 puntos sobre la base.
- **P2:** al menos +5 puntos sobre la base, con p < 0,01.
- **P3:** media neta > 0 en R; al menos 2 de 3 años positivos en examen; media > 0 sin las 5 mejores.

Si nada pasa, el mapa queda como forma de LEER (lección 26).

## Límites honestos
Nuestro mapa no es el suyo. Si pasa o falla, vale para un mapa basado en el interés abierto, no necesariamente para el de Sterling.
