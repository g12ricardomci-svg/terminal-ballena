# Preregistro: ¿el oro se despega del dólar? (tesis de Dalio), 18-dic-2026

Escrito ANTES de mirar los datos. Una sola pasada.

**Tesis.** Si los bancos centrales cambian dólares por oro (Dalio, 2025–2026), la relación inversa oro–dólar se debilita desde las sanciones a Rusia.

**Corte fijado:** 24-feb-2022.
- Período A: 2010-01-01 → 2022-02-23.
- Período B: 2022-02-24 → 2026-11-30.

**Datos (diarios):**
- Oro: GC=F de Yahoo (cierre).
- Dólar: índice DXY (DX-Y.NYB de Yahoo).
- Control de calidad: se compara el DXY con la inversa de EURUSD de HistData (corte a las 22 UTC). Si la correlación de los rendimientos es < 0,8, se usa EURUSD invertido como dólar y se dice.
- Rendimientos logarítmicos en los días comunes a las dos series.

**Hipótesis:**
- **H1:** la mediana de la correlación móvil de 120 días entre oro y dólar es MENOS negativa en B que en A, con una diferencia ≥ 0,15.
  - Bootstrap por bloques de 20 días (2000 réplicas, semilla fija).
  - El IC del 95 % de la diferencia debe excluir 0.
- **H2:** el porcentaje de días con oro y dólar subiendo juntos es mayor en B que en A, por ≥ 3 puntos.
  - Mismo bootstrap; el IC del 95 % debe excluir 0.
- **Descriptivo (no cuenta para aprobar):**
  - la beta del oro frente al dólar en A y en B;
  - la correlación por año;
  - el rendimiento del oro en dólares por año.

**Riesgos reconocidos:**
- La fecha de corte se eligió conociendo la historia.
- El oro subió muchísimo en B, y eso puede mover la correlación por otras causas (tipos reales, riesgo).

Pase lo que pase, esto es **contexto**, no una regla para operar.
