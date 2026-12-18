# Prerregistro · Las 2 estrategias de medias con mejor evidencia aún no probadas (18-dic-2026)

**Petición de la dueña:** "agarrar al iniciar la tendencia y aplicar la mejor estrategia de EMA que exista a nivel mundial".

**Investigación de Murphy:**
- No existe "la mejor EMA": todas las medias miden casi lo mismo (Levine y Pedersen 2016; Zakamulin).
- La evidencia fuerte está en horizontes largos, con muchos mercados y tamaño ajustado por volatilidad.
- Ya suspendieron aquí:
  - Clenow (≈ regla A de `preregistro_diario.md`);
  - la EMA 20/50/100;
  - todo lo de 30m.
- Quedan 2 sin probar.

## Datos
- Yahoo diario, pasado a cierre de mes, en los 9 mercados de `preregistro_diario.md`.
- **Para decidir:** hasta el 30-nov-2024.
- **Examen final:** dic-2024 → nov-2026 (24 meses). Se mira una sola vez.

## T1 · Momentum de serie temporal de 12 meses (Moskowitz, Ooi y Pedersen 2012; Hurst, Ooi y Pedersen 2017)
- Al cierre de cada mes y en cada mercado: **compra** si el retorno de los últimos 12 meses es > 0, **venta** si es < 0.
- Tamaño ajustado por volatilidad: peso = 10 % / volatilidad anualizada (desviación de los rendimientos diarios de los últimos 60 días × √252). Tope de 3 veces.
- Cartera: media de los mercados disponibles ese mes. Rendimiento mensual de la cartera.

## T2 · SMA de 10 meses (Faber 2007/2018)
- Al cierre de cada mes y en cada mercado: **comprado** si el cierre está por encima de la SMA de 10 cierres mensuales; si no, **fuera**.
- Solo compras. Mismo peso por volatilidad que en T1. Cartera = media de los mercados.

## Costes
- Spread por cada cambio de posición, como en `preregistro_diario.md`.
- Swap del 5 % anual (forex, oro e índices) y del 20 % (cripto) sobre el nocional mantenido.
- "Coste doble": el doble de los dos.

## Rival
- **T1:** los mismos meses y pesos, con el signo sorteado al azar (50/50).
- **T2:** los mismos meses y pesos, con "dentro / fuera" sorteado al azar con la misma proporción de meses dentro.
- 1.000 sorteos, semilla 20261217.
- Percentil = % de sorteos con un Sharpe menor que el real.

## Listón (TODO a la vez, en el periodo de decidir, desde que hay ≥ 3 mercados)
1. Sharpe neto con p ≥ 99 frente al rival.
2. Rendimiento medio > 0 con coste doble.
3. Contribución > 0 en ≥ 6 de los 9 mercados.
4. Rendimiento > 0 en ≥ 60 % de los años.
5. Solo en T2: caída máxima menor que comprar y mantener la misma cartera, con el mismo peso y siempre dentro.
6. Examen final: rendimiento > 0.

## Qué se informa además
- Cuántas operaciones (cambios de posición) al año: son pocas.
- Si se puede hacer con 10 $ y lote 0,01. Probablemente no: el ajuste por volatilidad necesita fracciones de lote.
- Nada de esto encaja con "entrar al inicio de la tendencia" en intradía: son señales mensuales.

**Trabajo:** Aronson implementa y mide, y Prado audita. Si aprueba, solo pasa a papel. Si suspende, se archiva sin variantes.
