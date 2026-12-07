# Biblioteca de la jefa

La jefa no "lee" PDFs: aprende de los datos reales de cada mercado. Lo que sí hace es aplicar los MÉTODOS de los mejores
libros y estudios, y cada uno pasa por su examen fuera de muestra antes de tocar dinero.

| Fuente | Idea | Dónde vive en la jefa |
|---|---|---|
| Ernest P. Chan, *Quantitative Trading* | Probar antes de operar; tamaño con Kelly | `examen_piezas`, `kelly_x` (medio Kelly: baja el riesgo si la ventaja es pequeña) |
| Ernest P. Chan, *Algorithmic Trading* | Reversión a la media y momentum; Hurst / razón de varianzas | modo REVERSIÓN, `fisica()` (persistencia) |
| Marcos López de Prado, *Advances in Financial ML* | Triple barrera (TP, SL, tiempo); validación sin fuga con EMBARGO; cuidado con probar muchas ideas | `simular`, embargo de 24 velas en `examen_piezas`, doble validación (pasado y reciente) |
| Guía de iniciación al trading cuantitativo | Hipótesis → prueba → riesgo | todo pasa por el examen; 2 % de riesgo; 3 stops al día |
| Oosterlee, Grzelak, Leitao, *Métodos numéricos en finanzas* | Modelos de precio y simulación | `simular` con spread, resultados en R |
| John Hull, *Options, Futures and Other Derivatives* | Volatilidad implícita y opciones | DVOL y put/call de Deribit en `opciones_btc` |
| Bouchaud, Bonart, Donier, Gould, *Trades, Quotes and Prices* | Microestructura: liquidez, barridos, impacto | barridos de liquidez, `llega_tarde`, spread en el examen |
| Baltussen, Da y otros; Gao, Han, Li, Zhou | Momentum intradía (la mañana predice el cierre) | `examen_intradia` |
| Bandt y Pompe; Kaufman; Lo y MacKinlay | Entropía, eficiencia fractal, persistencia | `fisica()`, `examen_fisica` |
| Rosenberg (Swarm AI); Numin (ICAIF 2024) | Inteligencia de enjambre, voto ponderado | `examen_enjambre` (10 agentes + ritmo horario) |
