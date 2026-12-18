# Fase de aprendizaje: 10 años de mercado (pedido de la dueña, 18-dic-2026)

"Revisa todo y aprende, lee todos los mercados desde 10 años antes."

## Cómo se aprende sin engañarse
- **Período de aprendizaje: 2016-01 → 2022-12.** Aquí se mira todo con libertad: tendencias, regímenes, volatilidad, cómo nacen y mueren las tendencias, retrocesos, días de la semana, meses y reacción a grandes eventos.
- **Período guardado: 2023-01 → 2026-12.** NO se mira durante el aprendizaje. Lo que se aprenda se escribe como HIPÓTESIS, con regla exacta y umbrales, y solo después se comprueba una vez en el período guardado.
- **Este mismo archivo recoge** las hipótesis y su resultado. Las lecciones que salgan de describir el pasado van a LECCIONES.md marcadas "descriptivo, sin probar".

## Mercados y datos
- Oro, BTC, ETH, S&P, Nasdaq, EUR, GBP, AUD y NZD.
- **Diario:**
  - Yahoo para índices, oro y cripto (ETH desde nov-2017).
  - Forex desde HistData: el cierre diario de Yahoo está roto (lección 20).

## Equipo
- **Aronson-B:** estudio descriptivo con datos.
- **Murphy:** cronología de grandes eventos 2016–2026 y cómo reaccionó cada mercado (contexto).
- **Prado:** auditoría.
- **Graham:** registro.

## Cronología y lecciones de contexto (Murphy, 18-dic-2026), con fuentes en el informe original
- **Eventos 2016–2022:**
  - Brexit (GBP −8 %, oro +4 %).
  - Trump 2016: de golpe y se dio la vuelta en horas.
  - Cripto 2017–2018: −83 % en 12 meses.
  - Volmageddon 2018, anunciado por un VIX en 9.
  - Diciembre de 2018: S&P −20 % el 24-dic.
  - COVID: el suelo coincidió con el QE de la Fed del 23-mar-2020.
  - Oro en récord en ago-2020.
  - BTC en máximo el día del IPC de 6,2 % (nov-2021).
  - Ucrania: se dio la vuelta en el día.
  - LUNA, EURUSD bajo la paridad, crisis de los gilts (GBP 1,03) y FTX.
- **Lecciones de contexto** (descriptivas, sin probar):
  1. En el pánico todo se correlaciona.
  2. Los bancos centrales marcan el régimen y los suelos.
  3. La volatilidad comprimida y las posiciones muy concentradas anticipan rupturas.
  4. El apalancamiento convierte un golpe en espiral.
  5. La primera reacción a un evento binario suele darse la vuelta.
  6. En fiestas, movimientos extremos (24-dic-2018); la causa no está confirmada.
  7. Los máximos de euforia pueden coincidir con un dato macro que cambia el régimen.
- 2023–2026: solo la lista de eventos (período guardado).

## Lo que enseñan 2016–2022 (Aronson-B, 18-dic-2026); detalle en aprendizaje_10_anos_informe.md
Sin mirar 2023 en adelante (comprobado con assert). Forex con HistData.

**Robustas** (se repiten en la mayoría de mercados y años):
1. La volatilidad llega en rachas: tras un día top 5 %, otro llega en ≤ 5 días el 36–57 % de las veces (normal: 16–21 %).
2. El ATR se dobla de un año a otro (2020 y 2022): con lote fijo, el riesgo en $ cambia.
3. El cruce EMA50/200 llega tarde: su primer mes acierta el 50–52 %, con −1,7 ATR en contra.
4. Retrocesos: mediana de 5,2 ATR (73 % del impulso). El 33 % rompe la tendencia. Un SL estrecho salta.
5. El día rompe un extremo de ayer el 81–90 % de las veces; el lado lo marca el cierre de ayer (mecánico).
6. Las tendencias limpias duran 1,5–4 meses; ¼ a ½ del tiempo es lateral.
7. Oro y dólar van en contra el 91 % del tiempo.

**Menos firmes:**
8. Suelos rápidos y con volatilidad; techos lentos y en calma (42 casos).
9. El barrido es lo normal (70–75 % de los extremos) y no anuncia el giro.
10. Las correlaciones cambian de régimen (BTC–Nasdaq de 0 a 0,57).
11. Calendario: ruido. Sospecha: viernes en forex y septiembre.
12. "El máximo semanal se hace lunes o martes" solo se cumple en cripto.

**Hipótesis para el período guardado 2023–2026** (NO probadas; antes de medir, las revisan Prado y la dueña):
- H1: rachas de volatilidad.
- H2: viernes vendedor en forex.
- H3: septiembre negativo.
- H4: profundidad de los retrocesos.
- H5: entrada tras un retroceso de 3 ATR en S&P, Nasdaq y ETH.

Reglas exactas en el informe de Aronson-B.

## EXAMEN 2023-01 → 2026-11 (Aronson-B, 18-dic-2026, una pasada sobre hipotesis_congeladas_2023_2026.md)
- **H5, paso previo en 2016–2022:** +0,10 R, n=88, p=0,51 frente al azar. No se retiró; ya no superaba al azar.

| Hip. | Resultado | ¿Pasa? |
|---|---|---|
| H1 Rachas | p ≤ 0,01 en 5/9 mercados (oro, BTC, S&P, Nasdaq, EUR); ATR posterior ≥ 1,3× en 0/9 | NO (a medias) |
| H2 Viernes vendedor FX | n=192, −0,024 %, t=−0,66, 0/4 pares | NO |
| H3 Septiembre | 15/36 negativos (2024 positivo en 9/9) | NO |
| H4 Retrocesos | Mediana 5,2 ATR, p75 7,1, 34 % > 100 % del impulso | SÍ (descriptiva) |
| H5 Entrada tras retroceso | n=53, −0,027 R, PF 0,95, p=0,42 | NO |

- **Conclusión:** ninguna hipótesis operable aprueba; nada pasa a demo.
- **Lo aprendido que se confirma:** la profundidad de los retrocesos (lección 22) y, en parte, las rachas de volatilidad (lección 21).
- **Hueco de datos:** forex del 16 al 30-nov-2026 (HistData no publicado).
- Archivos en scratchpad/examen10/, con hashes SHA-256.
