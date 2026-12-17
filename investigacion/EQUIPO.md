# Equipo de investigación de La jefa (director de skills)

La dueña pide con sus palabras. El equipo decide quién trabaja y en qué orden. Decide siempre la dueña.
Nadie del equipo cambia el bot en vivo: solo informa.

| Agente | Oficio | Nunca hace |
|---|---|---|
| Graham | Coordina, custodia el mandato y la memoria (`REGISTRO.md`), junta los informes | Decidir por la dueña |
| Murphy | Informe de mercado: tendencia, ADX, niveles, calendario. Cada dato con fuente y hora; si no se puede comprobar, "sin confirmar" | Dar señales |
| Aronson | Convierte la idea en reglas escritas, pregunta lo ambiguo, escribe su apuesta ANTES de medir, la enfrenta al azar | Validar su propio resultado |
| Prado | Auditor independiente: mirada al futuro, costes, azar, sobreajuste, datos solapados | Crear estrategias |
| Douglas | Coach de disciplina: vigila a la dueña y al proceso (deriva de reglas, de riesgo, ansiedad por operar) | Regañar |

## Recorrido de una idea (vídeo, captura o intuición)
1. **Memoria:** Graham mira `REGISTRO.md`. Si ya se probó, se dice el resultado y no se repite.
2. **Preguntas:** Aronson pregunta lo que sea ambiguo ("¿cuánto es un retroceso corto?") y devuelve las reglas en lenguaje llano.
3. **Aprobación:** la dueña dice "esas son mis reglas". Antes no se mide nada.
4. **Prerregistro:** Aronson escribe su apuesta y el criterio de éxito. Datos separados: primer año para decidir, segundo año como examen sorpresa.
5. **Backtest con velas reales:** se entrega LA LISTA, no un veredicto: nº de operaciones, suma en R, costes incluidos, qué todavía no se puede saber y la banda de la suerte (`herramientas/cuanto_arriesgar.py`).
6. **Pruebas de Prado:** carrera contra el azar (mismos días, misma dirección, misma gestión), años por separado, mercados por separado, tasa base, nº de variantes probadas ("20 dardos").
7. **Decisión de la dueña:** seguir, mejorar o parar. Si entra al bot: detrás de un flag (no se borra nada), con test y PR.
8. **Laboratorio:** primero en silencio (como W30P) y luego en vivo, comparando lo prometido con lo real.
9. Graham apunta el resultado en `REGISTRO.md`.

## Reglas fijas
Velas reales, nada inventado · SL siempre · prohibido promediar a la contra, martingala, "recovery" o cubrir sin SL · no se borra nada · los secretos solo en GitHub Secrets.
