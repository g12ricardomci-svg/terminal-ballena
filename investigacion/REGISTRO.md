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
| Carrera contra el azar (2 años) | William +0,87R (n=87) vs azar con mismo terreno y gestión +0,69R (azar ≥ William 29 %); azar sin tendencia +0,21R | ⚠️ Prado RECHAZA: había 11 entradas duplicadas (mismo mercado y hora). Sin duplicados William +0,68R (n=76) vs azar +0,73R → la entrada aún no supera al azar |
| Examen sorpresa (18 mercados, 2-nov→17-dic-2026) | William +0,63R (n=19) vs azar +0,04R (azar ≥ William 8,7 %) | Prado: acepta con reservas. IC95 [−0,02, +1,21]; depende de 2-3 operaciones y las fechas se solapan con KuCoin (solo los 9 mercados nuevos son fuera de muestra) |
| Gestión: breakeven 1R / 50 % en 1R / TP 2R (Aronson, prerregistrado) | Ninguna mejora: −0,38 a −0,43R vs DOL en los 2 años; breakeven año 2 = 0R | ❌ Se queda el TP en el DOL |

## Riesgo real con cuenta de $10 (lote mínimo 0,01; contratos estándar, SIN CONFIRMAR con Vantage)
SL típico de William en 30m (mediana de los últimos 60 días) → $ en juego con 0,01 lote:
Oro ≈ $22,6 · BTC ≈ $5,9 · NASDAQ ≈ $1,7 · GBP ≈ $1,4 · EUR ≈ $1,3 · AUD ≈ $1,1 · NZD ≈ $0,9 · S&P ≈ $0,3 · ETH ≈ $0,2.
Con $10, el 1 % son $0,10: solo ETH y S&P se acercan. Se comprueba con `herramientas/cuanto_arriesgar.py`.

## Avisos de la auditoría (Prado, 17-dic-2026)
- Los estudios hechos con `w_comp.py` cuentan algunas entradas 2-3 veces (mismo mercado y hora); casi todas eran ganadoras grandes. Las cifras de arriba basadas en esos datos están algo infladas.
- Los filtros se eligieron con los mismos 2 años de datos (más de 60 pruebas): riesgo de sobreajuste. Falta un examen de verdad fuera de muestra (señales en vivo desde hoy).
- El +0,7R medio se apoya en pocas operaciones de +9/+10R en oro (PAXG, no el CFD de Vantage). La mediana por operación es −1R.

## Estudio de frecuencia (Aronson 2, auditado por Prado, 17-dic-2026)
- Entradas simples y frecuentes en buen terreno (B sin filtros, C cada cierre 4H, D toque EMA20 30m): 10× operaciones, caída en R 4-15× mayor. No cumplen el prerregistro.
- Con SL mínimo 0,5 ATR y oro sin fin de semana (PAXG cotiza sábados, el XAU de Vantage no): William +0,43R (a1, n=21) / +0,36R (a2); azar ≥ William 27 % / 24 %. Aún sin ventaja demostrada de la entrada.
- D: +0,21R / +0,13R con 0 % / 6 % de azar ≥ D; C: azar ≥ C 0 % sin explicación todavía (revisar antes de creerlo).
- Tope de riesgo en el mensaje de William: 💵/⛔ con 0,01 lote frente a $5 (`TOPE_RIESGO`).

## Re-auditoría completa con datos limpios (Prado, 17-dic-2026)
Sin duplicados, oro sin fin de semana, SL ≥ 0,5 ATR. Rival: terreno sin restricciones +0,14R (n=7615). Mediana −1R en todo.
| Pieza | Datos limpios | Veredicto |
|---|---|---|
| 4H + diario | +0,05R vs solo 4H 0,00 | Dudosa |
| ADX 4H ≥ 20 | +0,10 vs −0,08 (los 2 años) | Se sostiene (débil) |
| 3 filtros (%R 4H, %R diario, EMA50) | +0,16 (n=62) vs rechazadas +0,10; %R 4H resta; oro −0,39 | No se sostiene |
| TP DOL vs 3R | DOL +0,10 · 3R +0,20 (2 años y 3 mercados) | DOL no se sostiene |
| 🔵 redondo | con +0,04 / sin +0,14 | No se sostiene |
| 〰️ W/M | con +0,18 / sin +0,05 (solo año 1) | Dudosa |
| Calidad A/B/C | A +0,09 · B +0,15 · C +0,02 | No se sostiene |
Las cifras anteriores de este registro (+0,61, +1,16, +1,43R…) estaban infladas. D (EMA20) suspendió el examen fuera de muestra (+0,01R). Ideas pendientes (Aronson): semanal ⭐, William 2H, Power of 3.

## TP 3R vs DOL con SL ≥ 0,5 ATR (Aronson 4 + Prado, 17-dic-2026)
- Examen limpio (16 mercados Yahoo, 2-nov→17-dic, oro GC=F), señales en terreno n=232: 3R +0,39R vs DOL +0,23R; diferencia +0,12, IC95 [−0,00, +0,26].
- KuCoin año 1 +0,18 (significativo), año 2 +0,02 (no). Con los 3 filtros de William (n=13) va al revés (−0,53, muestra diminuta).
- Prado: ACEPTO CON RESERVAS. 3R solo vale junto con el suelo de SL 0,5 ATR. Pendiente: decisión de la dueña (cambiar o prueba silenciosa).

## Batería de 10 pruebas (Yuri Rabassa) sobre William TP 3R + SL ≥ 0,5 ATR (17-dic-2026)
Lista de Aronson: 68 ops, +21,1R (+0,31R/op; KuCoin 56 ops, Yahoo 12). Pruebas de Prado; auditor a ciegas sin contexto.
| # | Prueba | Prado | Auditor a ciegas |
|---|---|---|---|
| 1 | Banda del azar (9,2 de 100 igualan) | En el borde | Se sostiene |
| 2 | Monos de entrada (27,8 de 100 superan) | En contra | Se sostiene |
| 3 | Monos de salida (7,5 de 100) | En el borde | — |
| 4 | Optimizador vs 120 versiones | En contra | Se sostiene (método discutible) |
| 5 | Meseta (vecinas 121 %) | A favor | Informa poco |
| 6 | Dos tramos (+26R / −4,9R) | En contra | Se confirma |
| 7 | Walk-forward (+11,2R, n=52) | A favor débil | Indistinguible de 0 |
| 8 | Montecarlo peor 5 % (15R) | A favor | No vale: con $10 y 0,01 lote el riesgo real ≈ 47 % por op |
| 9 | Spread doble (+0,27R) | A favor | No vale: faltan swap, deslizamiento, spread de fin de semana |
| 10 | Bajo llave = registro en vivo 📒 | Sin hacer | — |
Marcador corregido: 0 a favor firmes, 2-3 en el borde, 3-4 en contra, 1 sin hacer. BTC aporta +16R de 21 (6 ops de fin de semana). 33 de 68 ops pasan el tope de $5 (oro y BTC). Recomendación del equipo: no operar dinero real todavía; registro en vivo + estudiar "terreno + salida".

## 17-dic-2026 · "La clave es la paciencia" (idea del usuario tras la pérdida del S&P)
Prerregistro: `investigacion/preregistro_paciencia.md`. Las mismas 74 ops limpias de William (TP 3R, SL suelo 0,5 ATR).
| Versión | Decide (n=28, base +0,86R) | Examen (n=46, base +0,04R) | Todo (base +0,35R) | ¿Le gana al azar? |
|---|---|---|---|---|
| A · esperar a que el toque llegue a un nivel previo | +0,67R (n=12) | +0,17R (n=24) | +0,33R | no (20 % / 57 %) |
| B · orden límite 0,3R más a favor | +0,43R (24 llenas) | +0,35R (40 llenas) | +0,38R | — (empeora donde decide) |
| C · pausa 24 h tras una pérdida | +0,82R (n=22) | +0,11R (n=36) | +0,38R | no (26 % / 52 %) |
Veredicto: ninguna pasa (todas empeoran en la mitad que decide). El bot se queda como está.
Nota: B mejora en el examen y con lote fijo arriesga ~30 % menos dinero por señal; se vigila, sin activar.
William ya "espera": toque al extremo + salida del extremo + vela de giro + filtro %R 4H.

## 17-dic-2026 · "Mirar el presente y no casarse con la temporalidad mayor" (idea del usuario)
Misma regla de William; solo cambia de dónde sale la tendencia. Mismo corte decide/examen que la prueba de la paciencia.
| Terreno | Decide | Examen | Total | Caída máx | Peor racha |
|---|---|---|---|---|---|
| Bot hoy (4H = diario + ADX 4H) | +0,86R (n=28) | +0,04R (n=46) | +26R | 11R | 11 |
| 30m + filtros 4H/diario | +0,20R (n=229) | +0,06R (n=263) | +61R | 23R | — |
| 1H + filtros | +0,31R (n=165) | +0,07R (n=169) | +63R | 22R | — |
| Solo 30m (presente puro) | +0,17R (n=615) | +0,14R (n=675) | +197R | 51R | 18 |
Lectura: el presente puro es más estable (positivo en las dos mitades, en BTC/ETH/oro y en Yahoo +0,19R, n=236;
con spread doble +0,11R), pero gana poco por operación (igual que entrar al azar a favor, +0,14R) y sus rachas
(18 pérdidas seguidas, caída 51R) no caben en una cuenta de $10. No se activa en real. Propuesta: medirlo en papel.

## 17-dic-2026 · Equipo: "presente manda, pasado aconseja" (Aronson + auditoría de Prado)
Aronson (prerregistro + informe en scratchpad/equipo/*_hibrido.md), 3 versiones; ninguna cumple todo lo prerregistrado:
V1 presente 30m + veto solo si el 4H va en contra (+0,17 / +0,26R) · V2 doble riesgo si el pasado acompaña (+0,24 / +0,19R)
· V3 sin entrar pegado a nivel del pasado (+0,15 / +0,19R). Subgrupo descriptivo "30m + 4H + diario a favor": +0,60 / +0,39R.
Prado — marcador 2 a favor, 1 borde, 5 en contra:
- ⚠️ Duplicados: 37 de 40 ops BTC/ETH del tramo Yahoo repiten las de KuCoin (también afectan a las tablas de "paciencia"
  y "presente" de hoy y a ops_william.csv: 6 ops). Sin duplicados ni cripto en fin de semana: subgrupo +0,43 / +0,31R.
- Limpio, el subgrupo NO gana al azar en su propio terreno (p80 / p79; azar +0,28 / +0,05R). V1 limpio p50 / p86.
- Sin mirada al futuro; SL no diminutos (mediana 1,72 ATR). Estabilidad en el borde (sin oro, decide +0,16R).
- 9 versiones prerregistradas hoy: un p95 por suerte es probable (37-54 %).
- $10 a 0,01 lote: pérdida mediana BTC $6,4 · oro $18,5 · ETH $0,34; 45 % de las ops pasa el tope de $5.
Decisión del equipo: archivar V1-V3; el subgrupo solo podría ir a papel silencioso con un prerregistro nuevo. Nada real.
Pendiente técnico: quitar BTC/ETH del tramo Yahoo en los scripts de investigación (ya están en KuCoin).

## 17-dic-2026 · "Retroceso con poco volumen" (captura de order flow / Wyckoff)
Prerregistro: `investigacion/preregistro_volumen.md`. Volumen real: KuCoin 5m BTC/ETH (2 años, re-descargado con volumen),
Yahoo futuros de índices (desde 2-nov). Sin cripto en fin de semana. Ratio = vol. 6 velas hasta el toque / 12 anteriores.
| Conjunto | Decide: poco vol / mucho vol | Examen: poco vol / mucho vol | ¿Gana al azar? |
|---|---|---|---|
| Presente puro BTC+ETH+índices | +0,19R (n=193) / +0,10R (n=146) | +0,11R (n=155) / −0,07R (n=128) | p69 / p80 → no |
| Presente puro oro (PAXG, volumen del token) | +0,27R / +0,17R | +0,03R / +0,24R | p62 / p19 → no |
| William (pocas ops) | +1,00R (n=8) / −1,00R (n=3) | −0,50R (n=8) / −0,11R (n=9) | p78 / p12 → no |
Veredicto: va en la dirección de la idea en BTC/ETH/índices, pero no supera al azar. No entra al bot.
Siguiente paso: el order flow de verdad (volumen comprador vs vendedor por vela = delta) está gratis en Binance
(data.binance.vision, columnas "taker buy volume"); desde este entorno ese host está bloqueado.
**Parte 2 · Delta real (Binance, data.binance.vision, taker buy volume, BTC/ETH 5m, dic-2024→16-dic-2026):**
| Conjunto | Decide: retroceso sin agresores / con agresores | Examen | ¿Gana al azar? |
|---|---|---|---|
| Presente puro BTC+ETH | +0,42R (n=111) / +0,02R (n=228) | +0,13R (n=80) / −0,02R (n=151) | p97 / p73 → no (examen) |
| William (pocas ops) | +1,67R (n=3) / 0,00R (n=8) | −0,33R (n=6) / −0,11R (n=9) | p73 / p17 → no |
Veredicto: la mejor pista de hoy (mejor en las dos mitades y fuerte en la primera), pero no pasa en el examen. No entra.
Además, en vivo haría falta el delta en tiempo real de Binance (api.binance.com), que este entorno no tiene.
Datos guardados en scratchpad/bn y esc/w_delta.pkl para volver a medir con más meses.

## 17-dic-2026 · Video "enseñarle a ver a la IA" (3 ideas)
**Idea 3 · Horarios fijados antes de medir** (`investigacion/preregistro_horarios.md`, datos limpios):
| Conjunto | Decide: en horario / fuera | Examen: en horario / fuera | ¿Gana al azar? |
|---|---|---|---|
| William | +1,40R (n=10) / −0,20R (n=10) | −0,50R (n=16) / −0,16R (n=19) | p91 / p12 → no |
| Presente puro | +0,12R (n=308) / +0,27R (n=183) | +0,09R (n=298) / +0,06R (n=263) | p18 / p57 → no |
Veredicto: el horario no mejora a William. No entra.
**Idea 1 · 10 casos dibujados ANTES del resultado:** `investigacion/casos_william_1.png` y `_2.png` (10 entradas reales
al azar de William, BTC/ETH/oro, días laborables, sin mostrar si ganaron). La dueña marca sí/no y por qué.
**Idea 2:** con sus porqués se escriben sus criterios ocultos y se prueban (apuesta antes, examen, azar).

## 17-dic-2026 · Auditoría de Prado: volumen, delta y horarios
Reproduce las cifras de Graham. Sin mirada al futuro (la ventana cierra ≥ 30 min antes de entrar; Binance y KuCoin
alineados, correlación 0,9975). Sin duplicados ni fines de semana, pero 55 pares BTC/ETH a la misma hora (n real menor).
- Delta: rival justo en su terreno p98 (decide) / p76 (examen) → no pasa. Quitando las 10 mejores, el examen cae a −0,28R.
  Con ventana de 8-12 velas o umbral +0,05 se da la vuelta: es una isla, no una meseta. ETH se invierte en el examen.
- Volumen: la mejora del examen viene de 6 semanas de índices de Yahoo; en KuCoin apenas +0,07R / −0,02R.
- Horarios: reproducidos; moviendo ±1 h, "fuera de horario" igual o mejor.
- Dardos del día: 13 pruebas × 2 mitades; un ≥ p97 por suerte ≈ 55 %. Bonferroni pediría p99,6.
- En vivo: no hay delta en tiempo real en este entorno (Binance publica el archivo diario al día siguiente).
Decisión: archivar volumen y horarios. Delta: solo volver a medir con prerregistro nuevo (6 velas, umbral 0) en datos
nunca vistos (Binance 2019 → nov-2024). Nada en el bot ni en real.
Informe: scratchpad/equipo/auditoria_prado_volumen_delta_horarios.md

## 17-dic-2026 · Revisión del equipo a los criterios de la dueña ("inicio de tendencia"), ANTES de medir
Archivos: `investigacion/revision_aronson_criterios.md`, `investigacion/revision_prado_criterios.md`. Sin resultados en R.
- Aronson: los criterios 1, 2, 3, 5 y 6 se convierten en reglas; el 8 y parte del 4 solo se saben después (son etiqueta o
  gestión, no entrada). Frecuencia con los números de Graham: en 30m ~5 señales/año/mercado (demasiado poco); el freno
  es "pausa 12 velas en 2 ATR". Propone pausa ≥ 8 velas en ≤ 3 ATR.
- Prado: rechaza el borrador tal cual; 12 condiciones obligatorias (nada con velas futuras, ~22 perillas fijadas antes,
  barrido y volumen fuera de la regla, enseñanza dic-2024→dic-2026 / examen Binance 2019→nov-2024 BTC/ETH una sola vez,
  revisión a ciegas 10 de la regla + 10 al azar, umbral p99 contra rival en su terreno + 5 requisitos, oro sin examen).
- Riesgo con 0,01 lote (1 ATR, mediana 60 días): oro 5m $3,2 · 30m $10,2 · BTC 5m $1,1 · 30m $3,1.

## 17-dic-2026 · Revisión visual a ciegas: regla "inicio de tendencia" v1 (13 casos)
`investigacion/casos_inicio_*.png`. Regla congelada en scratchpad/aronson_crit/regla_v1.py (Aronson corrigió antes un
fallo: el retroceso se medía desde el final del impulso y hacía entrar tarde).
La dueña: "Ahora sí, están correctas, esa es la forma correcta". Marcó los 13 como buenos:
- los 10 que la regla acepta: 10/10 (umbral ≥ 7/10) ✅;
- los 3 que la regla rechaza (5: cerró de vuelta dentro del rango · 6: impulso flojo · 9: retroceso hondo) también le
  parecieron buenos → la regla es más estricta que su ojo en esos 3 pasos. Se mantiene la regla (más estricta = más
  segura); no se afloja sin prerregistro.
Pendiente de Prado: la comparación con 10 casos al azar no se hizo en esta tanda.
Siguiente paso: prerregistro y examen único con datos nunca usados (Binance BTC/ETH 2019 → nov-2024).

## 17-dic-2026 · EXAMEN único "inicio de tendencia" v1 · parte 1 cripto (Binance, datos nunca usados)
Prerregistro: `investigacion/preregistro_inicio_tendencia.md` (regla sha256 7c00255e…, sin tocar). BTC/ETH ene-2019→nov-2024,
PAXG ago-2020→nov-2024, días laborables, spread incluido, una posición por mercado, salida por tiempo 4 días.
- BTC+ETH: n=996 · −0,095R/op · suma −94R · acierto 22,7 % · caída máx 106R · peor racha 21.
- BTC −0,12R · ETH −0,08R · PAXG −0,11R · positivos solo 2 de 6 años · spread doble −0,20R · sin las 5 mejores −0,11R.
- Contra el azar en su propio retroceso (Rival A): p13 → PEOR que entrar al azar. 17 de 18 variantes de sensibilidad negativas.
- Rival B: no válido (miraba al futuro); Prado lo redefinirá.
Veredicto según prerregistro: SUSPENDE en cripto. Parte 2 (forex, índices, XAU con Dukascopy) en curso.

## 17-dic-2026 · Las 3 preguntas del video (ventaja o suerte, peor racha, auditor a ciegas) — William actual

Lista: 68 operaciones cerradas del William del bot (terreno mayor), sin los duplicados de Yahoo en BTC y ETH. Van de abr-2025 a dic-2026.

1. **¿Ventaja o suerte?** Sin ventaja, el acierto sería del 25 %, justo el empate con TP 3R.
   - Todo el periodo: +20R, 22/68 aciertos (32 %). Sacar esto por suerte pasaría unas **11 de cada 100** veces (binomial; con bootstrap centrado, 12).
   - Antes del corte: +24R en 28 ops, **1 de cada 100**. Pero es el tramo donde se ajustó la regla.
   - Examen (desde el 6-feb): −4R en 40 ops, 22 % de aciertos, **70 de cada 100**. En datos nuevos no se distingue del azar.
   - Restando el spread en R (de media 0,045R por op), el total queda en +17R y el examen en −0,15R por op.
2. **Peor racha** (orden barajado 1.000 veces):

   | | Caída real | Mediana | Peor 5 % | Arriesgando 1 %, peor 5 % |
   |---|---|---|---|---|
   | Todo el periodo | 11R | 9R | **16R** | ≈ 14 % de la cuenta |
   | Solo examen | | | 17R | ≈ 16,5 % |

3. **Auditor a ciegas** (agente nuevo que solo vio los resultados):
   - Sesgos: sobreajuste (salto de +0,86R a −0,10R); muchas pruebas; dependencia de Bitcoin (+16R de +20R); pocas ops; datos KuCoin y Yahoo ≠ Vantage.
   - Costes optimistas: spread fijo, sin swap, sin deslizamiento.
   - Con una cuenta de 10 $ no se puede arriesgar el 1 %. Una racha de 11R supera el tope de 5 $ si 1R ≥ 0,5 $.
   - Preguntas que deja: contar todas las variantes; 1R en dólares por mercado; qué pasa sin BTC; qué pasa cuando SL y TP caen en la misma vela; swap; contrastar con el historial real de Vantage; ops en demo.

**Conclusión honesta:** la ventaja de William no está demostrada en el examen. No se cambia el bot; sigue midiéndose en vivo.

Examen "inicio de tendencia", parte 2 (Dukascopy): **bloqueada**. Dukascopy devuelve 429 casi siempre, y no se usará un User-Agent de navegador para saltarse su límite. Opciones: HistData (forex y XAU) o dejarla "sin examen". La parte 1 ya suspende.

## 17-dic-2026 · Examen "inicio de tendencia" parte 2 (HistData, 2019 → nov-2024): SUSPENDE en todos los mercados

Una sola pasada, con la regla congelada (regla_v1) y la fuente cambiada en el prerregistro antes de ver datos (HistData 1m, EST → UTC).

| Grupo | n | Media R | Aciertos | Rival A (p) | Spread doble | Años > 0 | Veredicto |
|---|---|---|---|---|---|---|---|
| Forex (EUR, GBP, AUD, NZD) | 1674 | −0,29 | 17,7 % | p1 | −0,41 | 0/6 | SUSPENDE |
| Índices (S&P, Nasdaq) | 829 | −0,02 | 24,6 % | p6 | −0,07 | 1/6 | SUSPENDE |
| Oro (XAU + PAXG) | 614 | −0,07 | 23,3 % | p12 | −0,13 | 2/6 | SUSPENDE |
| Cripto (BTC + ETH, parte 1) | 996 | −0,10 | 22,7 % | p13 | −0,20 | 2/6 | SUSPENDE |
| **Total (9 mercados)** | **3906** | **−0,16** | 21,1 % | **p0,3** | −0,26 | 0/6 | **SUSPENDE** |

- **Por mercado:** solo el S&P sale en positivo (+0,05R); los 8 restantes salen en negativo. EUR −0,34 · GBP −0,10 · AUD −0,39 · NZD −0,30 · XAU −0,05 · Nasdaq −0,09.
- **Sensibilidad:** 6 variantes por mercado (42 en total). Solo salen algo positivas en el S&P (5 de 6) y en el oro (1 de 6, +0,01). No hay ninguna zona sólida.
- **En forex el spread pesa mucho:** el SL de 30m es corto frente al spread fijo. Aun así, la regla queda por debajo del Rival A (p1).
- **Conclusión:** ver bien el inicio de tendencia (10/10 en la revisión visual) no da ventaja con TP 3R en 30m, en ninguno de los 9 mercados. **Se archiva** y no se rescata con filtros.
- Las operaciones están en `scratchpad/equipo/examen_inicio_tendencia_ops_parte2.csv` (privado).

## 17-dic-2026 · 12 salidas para la entrada "inicio de tendencia" + video Orion One: NINGUNA aprueba

Preregistro: `preregistro_salidas.md`. 12 salidas × (todas las entradas / solo a favor de 4H) = 24 pruebas. 9 mercados, 2019 → nov-2024, rival A con la misma salida y listón p ≥ 99,8.

| Salida | Todas: media R | Todas: aciertos | Todas: p rival | A favor 4H: media R | A favor 4H: p rival |
|---|---|---|---|---|---|
| TP 1R | −0,12 | 44 % | p2 | −0,11 | p2 |
| TP 1,5R | −0,12 | 35 % | p6 | −0,09 | p6 |
| TP 2R | −0,13 | 29 % | p2 | −0,09 | p5 |
| TP 2,5R | −0,14 | 25 % | p1 | −0,09 | p4 |
| TP 3R | −0,16 | 21 % | p0 | −0,11 | p1 |
| TP 4R | −0,18 | 17 % | p0 | −0,13 | p0 |
| Extremo del impulso | −0,14 | 45 % | p5 | −0,12 | p10 |
| Medida del rango | −0,19 (n 1679) | 40 % | p73 | −0,14 | p96 |
| Break-even a 1R | −0,14 | 14 % | p3 | −0,11 | p4 |
| Salida por tiempo (12 h) | −0,19 | 17 % | p0 | −0,14 | p0 |
| Stop que sigue | −0,13 | 21 % | p6 | −0,11 | p3 |
| **Escalonado 50/30/20 (Orion)** | −0,13 | 44 % | p2 | −0,11 | p1 |

- **Las 24 pruebas dan media negativa**, también sin spread doble. Casi todas quedan **por debajo del rival al azar**.
- Ningún grupo tiene más de 4 de los 9 mercados en positivo, ni más de 1 de los 6 años.
- Solo salen algo positivos el S&P (+0,07/+0,08), BTC/ETH (+0,02/+0,05) y XAU con TP 2–2,5R a favor de 4H. Son márgenes de céntimos que no pagan un spread más alto: es ruido.
- **Conclusión:** el problema está en la entrada, no en el TP. Cambiar la salida no crea ventaja. **Se archiva.** No se añaden salidas nuevas.

**Video "Orion One"** (herramienta de pago).
- **Prado:**
  - El "70 % de aciertos" no viene con datos.
  - "R:B < 2 = esperanza negativa" es falso: depende del % de acierto.
  - NetBrot, el "oscilador de intenciones", la macro y la "confianza" son cerrados y no se pueden medir.
  - Lo medible ya se probó: SL por ATR, tendencia mayor, volumen y delta, cerrar la mitad pronto. Ninguno dio ventaja clara.
  - El TP escalonado se ha medido aquí arriba y suspende.
- **Douglas:**
  - Con 10 $ y lote 0,01, el lote mínimo fija el riesgo. Valor aproximado de 1R: S&P ~0,14 $, ETH ~0,30 $, Nasdaq ~0,80 $, EUR ~1,20 $, BTC ~5,8 $, oro ~15 $.
  - Una racha de 11–17R solo se aguanta en S&P y ETH.
  - El 50/30/20 no se puede hacer con 0,01; haría falta 0,10, es decir, 10 veces más riesgo.
  - Recomendaciones:
    1. Operar solo donde 1R ≤ 0,50 $.
    2. Parada a 7 $ y semana en demo, sin subir el lote.
    3. Antes de cada orden, confirmar en Vantage el valor de 0,01 y el spread.

## 17-dic-2026 · ¿Qué hay detrás de OrionONE? (lectura de sus propias fuentes)

- **Quién lo vende:** Whale Analytics ("Whale Tech Analytics"), en whaleanalytics.tech. El pie de la web dice "© 2026 Falcon DevLabs FZ-LLC"; FZ-LLC es una sociedad de zona franca.
  - Su aviso legal dice que no dan asesoramiento financiero: "solo somos desarrolladores de hardware y software".
  - En su web no aparece ningún regulador financiero.
- **El botón "Ver Historial Auditado"** dice: "Verifica nuestro rendimiento en una cuenta real, auditada por un tercero independiente".
  - Lleva a un PDF en Google Drive, el **"Dossier de Backtesting"** (ago-2025). Es una **simulación**, no una cuenta real, y no nombra a ningún auditor.
  - Datos que da: julio 2023 – julio 2025, 10.000 € simulados y 1,5 % de riesgo por operación. Total "103.051,75 €" en todos los mercados: BTC, NVDA, MSFT, AAPL y EUR/USD, cada uno con una estrategia distinta.
  - **No da** lista de operaciones, ni número de operaciones, ni % de acierto, ni drawdown, ni Sharpe, ni el detalle de costes. Explica qué son esas métricas, pero no publica sus valores.
- **El "White Paper técnico"** (otro PDF en Drive) describe "3 agentes de IA" (contexto, vectorial y correlación) y un "psico-índice" basado en VIX, skew y flujo de órdenes.
  - **No da ninguna fórmula.**
  - Del "NetBrut", el dossier solo dice que es la "convergencia del precio Neto (valoración real) y Bruto (especulativo)".
  - El "oscilador de intenciones" no tiene definición.
- **Conclusión:**
  - Su sistema **no se puede reconstruir** ni medir con nuestros datos.
  - El "historial auditado" es un backtest sin operaciones, presentado como si fuera una cuenta real auditada. Eso es una **señal de alerta**.
  - Lo único medible (SL por ATR y TP escalonado) ya se midió aquí y no dio ventaja.

## 17-dic-2026 · Piezas de OrionONE en versión abierta: las 5 SUSPENDEN

Prerregistro: `preregistro_orion.md`. 9 mercados, 2019 → nov-2024 (Binance + HistData; el VIX diario sale de Yahoo). Listón: p ≥ 99 frente al rival de la misma semana.

| Pieza (lo que describe OrionONE) | n | Media R | Aciertos | Spread doble | p rival | Mercados > 0 | Años > 0 | Veredicto |
|---|---|---|---|---|---|---|---|---|
| A · Ruptura tras compresión ("estrategia de Bitcoin") | 4906 | −0,10 | 30 % | −0,20 | p0 | 2/9 | 0/6 | SUSPENDE |
| B · Vuelta al equilibrio en calma (agentes vectorial y de contexto) | 1118 | −0,18 | 25 % | −0,28 | p98 | 3/9 | 0/6 | SUSPENDE |
| C · Ruptura + régimen 4H | 2702 | −0,09 | 30 % | −0,19 | p0 | 4/9 | 0/6 | SUSPENDE |
| D · Miedo VIX → comprar S&P/Nasdaq (psico-índice) | 80 | +0,05 | 35 % | +0,05 | p91 | S&P +0,10 · Nasdaq 0,00 | 4/6 | SUSPENDE |
| E · Rango esperado al 95 % (vender arriba, comprar abajo) | 2075 | −0,14 | 19 % | −0,22 | p100 (*) | 2/9 | 1/6 | SUSPENDE |

- **(\*) B y E:** quedan por encima del rival solo porque el rival pierde aún más. Su media sigue siendo negativa.
- **D, la única pieza en positivo:**
  - n = 80, muy pocas operaciones;
  - sin las 5 mejores, baja a −0,08;
  - depende de 2023–2024 (+1,40 y +0,93), con 2020 y 2022 muy negativos;
  - no llega al listón;
  - de acuerdo con el prerregistro, no pasa ni a papel.
- **Conclusión:** traducidas a reglas que se pueden comprobar, las piezas de OrionONE **no tienen ventaja** en 30m. Se archivan; no se añaden piezas nuevas.
- NetBrut, el oscilador de intenciones y la macro no se pueden probar porque el vendedor no publica cómo se calculan.

## 18-dic-2026 · Enfoque contrario: tendencia en diario + EMA 20/50/100 (diario y 4H) → las 3 SUSPENDEN

- **Prerregistro:** `preregistro_diario.md`.
- **Trabajo:** Aronson implementó y midió. Prado lo auditó repitiendo el cálculo desde cero (mismas operaciones, diferencia en R de 1e-15) y reprodujo 2 operaciones a mano.
- **Datos:** Yahoo diario hasta nov-2024 para decidir, y un examen final de dic-2024 a dic-2026. El 4H sale de Binance y HistData, 2019 → nov-2024.
- **Costes:** spread más swap (5 % anual en forex, oro e índices; 20 % en cripto).

| Regla | n | Media R | Coste doble | Percentil vs rival | Mercados > 0 | Años > 0 | Sin las 5 mejores | Examen final | Veredicto |
|---|---|---|---|---|---|---|---|---|---|
| A · Máximo de 50 días + SMA100, stop que sigue (diario) | 1344 | −0,02 | −0,16 | p38 | 4/9 | 44 % | −0,06 | −0,01 (n 125) | SUSPENDE |
| B1 · EMA 20/50/100 (diario) | 713 | +0,13 | −0,21 | p97,5 | 4/9 | 49 % | −0,08 | +0,24 (n 62; sin las 5 mejores, −0,22) | SUSPENDE |
| B2 · EMA 20/50/100 (4H) | 1174 | +0,11 | −0,05 | p100 | 4/9 | 83 % | +0,03 | no hay | SUSPENDE |

- **Todo lo positivo viene de BTC y ETH.** Sin ellos, la media es negativa en las tres reglas (−0,11, −0,10 y −0,08). El forex pierde en todas.
- **Las compras ganan y las ventas pierden** (B1: +0,45 frente a −0,30). Es la subida de la cripto entre 2014 y 2024: "comprar y aguantar con stop", no una ventaja repartida.
- **El swap se come la ventaja.** Solo como dato, sin swap: A +0,11, B1 +0,46, B2 +0,26. El contrato manda: 5 % y 20 %.
  - Prado: un 5 % que se paga siempre es pesimista en forex y razonable en índices. El swap real de Vantage está sin confirmar.
- **El rival de B2 es justo** (Prado). La entrada por cruce sí elige mejor el momento que el azar, pero eso no basta para aprobar.
- **Riesgo a 0,01 lote:**
  - S&P: 1,46 $ en diario y 0,58 $ en 4H.
  - ETH: 4,11 $ en diario y 1,54 $ en 4H.
- **"La EMA 20/50/100 de los bancos":** no supera el listón en ningún marco temporal.
- **Conclusión:** nada pasa a papel. Las tres se archivan, sin variantes. El bot no cambia.

## 18-dic-2026 · "La mejor EMA del mundo": investigación (Murphy) + TSMOM 12m y SMA 10 meses → SUSPENDEN

**Murphy (fuentes académicas y libros):**
- No existe "la mejor EMA". Todas las medias miden casi lo mismo (Levine y Pedersen 2016; Zakamulin).
- La evidencia fuerte está en horizontes largos (meses), con muchos mercados, tamaño ajustado por volatilidad y aguantando ganancias. Desde 2010 los resultados son más flojos (AQR; Huang y otros 2020).
- No hay evidencia seria en 30m ni en 4H.
- No encontró ninguna fuente de que "los bancos usen la EMA 20/50/100".
- Clenow ≈ nuestra regla A (ya suspendió).

**Prerregistro:** `preregistro_tendencia_lenta.md`. Aronson implementó y midió. Prado lo auditó repitiendo el cálculo desde cero (diferencia de 1e-16).

| | T1 · TSMOM de 12 meses | T2 · SMA de 10 meses (Faber) |
|---|---|---|
| Rendimiento anual neto | −1,5 % | +0,8 % |
| Sharpe neto | −0,26 | +0,17 |
| Percentil frente al rival | p100 (no significa nada, por el swap del rival; sin costes, p99,2) | p96,3 |
| Coste doble | −5,9 % | −1,9 % |
| Mercados en positivo | 5/9 | 5/9 |
| Años en positivo | 29 % | 54 % |
| Caída máxima | 42 % | 17 % (comprar y mantener: 38 %) ✓ |
| Examen final (dic-24 → nov-26) | −1,7 %/año | −3,4 %/año |
| Veredicto | SUSPENDE | SUSPENDE |

- **Solo como dato, sin swap:** T1 +2,8 %/año y T2 +3,5 %/año. Ni así aprueban: T1 falla en mercados y T2 en el examen.
- El forex hunde la cartera. El swap del 5 % que se paga siempre es pesimista, pero el contrato manda.
- **Con 10 $ es imposible:** el lote mínimo en los 9 mercados exige unos 38.500 $.
- Se archivan.

**Patrones visuales de EMA (Murphy; no pudo ver imágenes porque la red bloquea los hosts de gráficos):**
- La prueba más grande encontrada es el retroceso a la EMA 9/21 en el Russell 1000: 73.601 operaciones, igual que al azar.
- Catálogo, por prioridad:
  1. "Holy Grail" de Raschke;
  2. primer retroceso tras el cruce 20/50;
  3. "EMA Crossback" de Kell;
  4. "Wedge Pop" de Kell;
  5. GMMA de Guppy.
- **Siguiente paso:** dibujar casos reales de P1 y P2 para la revisión visual de la dueña (paso 4b). Se mide solo si ella los acepta.

## 18-dic-2026 · Las 4 entradas de EMA de la dueña (cruce, retroceso a la zona, rebote, triple abanico): ARCHIVADAS en la revisión visual
- **Origen:**
  - ~20 imágenes de tutoriales de la web y el texto de la dueña con 4 tipos de entrada y salida;
  - pasados a reglas exactas en `criterios_ema_duena.md`, en 4H y en los 9 mercados.
- **Revisión visual a ciegas** (paso 4b), hecha por los agentes a petición de la dueña ("que los agentes lo hagan"): Aronson dibujó y Douglas revisó con los criterios y las imágenes de la dueña.

| Ronda | Cruce | Retroceso | Rebote | Abanico |
|---|---|---|---|---|
| v1 (semilla 20261218) | 0/5 | 2/5 | 2/5 | 2/5 |
| v2 (semilla 20261219) | 2/5 (8 señales en 6 años) | 3/5 | 0/5 | 2/5 |

- **Correcciones de la v2:** entrar cerca de la EMA, solo el 1.º o 2.º retroceso, mecha ≥ 2 × el cuerpo y no perseguir velas gigantes.
- **Fallo constante:** entrar persiguiendo, al final del movimiento, o con las EMAs planas o enredadas. Es lo contrario de lo que pide la dueña.
- Las imágenes de tutoriales salen perfectas porque se eligen después.
- **Conclusión:**
  - Ninguna pasa el filtro visual, así que no se mide ninguna.
  - No hay tercera ronda: seguir ajustando hasta que "se vea bien" sería ajustar a los datos.
  - El bot no cambia.

## Escaneo EMA en vivo con la tendencia (18-dic-2026, 06:20 UTC) — Aronson
- Marcos: D, 4H, 1H, 5m, 3m. Tendencia = acuerdo diario+4H con EMA20/50.
- Resultado: tendencia bajista en BTC, EUR, GBP, AUD, NZD. Oro, ETH, S&P y Nasdaq mixtos o laterales.
- EUR, AUD y NZD estaban en la zona 20–50 en 4H, pero el retroceso seguía en marcha en 1H/5m/3m y no había vela de rechazo. Planes: ninguno → "no perseguir".
- SL con ATR: el más lejano entre (mínimo del retroceso − 0,1 ATR) y 1,5 ATR14 desde la entrada.
- Coste con ese SL:
  - Forex 5m/3m: spread 0,43–1,08R 💸, no sale a cuenta.
  - 4H: 0,01–0,08R.
  - BTC 5m/3m: 0,11–0,17R, asumible.
- En 4H, 1R a 0,01 en BTC/forex suele superar 0,50 $.
- Datos 3m: KuCoin sin velas de 3m; se construyeron desde 1m de Yahoo.
- Lectura de gráfico, no validado. Bot sin cambios.

## Enfoque y modelos CRT en diario (vídeo de Sebas), 18-dic-2026 — Aronson, una pasada
- **Continuación** (acierto frente a base; decidir / examen):
  - C+: 64,6 frente a 50,5 / 63,7 frente a 48,7.
  - C−: 55,8 frente a 45,6 / 56,9 frente a 47,6.
  - El "72 %" sale solo en oro, S&P, Nasdaq y BTC (68–71 %).
  - En las velas de Yahoo de forex, C+ acierta ~47 %: los máximos y mínimos de forex en Yahoo no son fiables.
- **Reversión:**
  - R+ 35 % y R− 34 % frente a una base de ~50 %.
  - "Objetivo completado" acierta MENOS que "mitad de la nada" (R−: 24 frente a 37 / 18 frente a 38).
- **Prueba operable** (apertura a cierre de t+1, doble spread, swap): las 4 medias son negativas en los dos periodos.
  - Mercados positivos: como mucho 3 de 9.
  - Ninguna llega a p ≥ 99 con media positiva.
- **Veredicto:** NINGUNO PASA.
  - El enfoque se queda como forma de leer (lecciones 16 y 19).
  - La afirmación de la reversión queda desmentida.
- Archivos en scratchpad/enfoque_crt/.

### Auditoría de Prado (18-dic), con código independiente
- **Coincide:** n, aciertos, bases y medias netas son iguales a los de Aronson. No mira el futuro, no hay días duplicados, la última vela está completa y el rival es correcto.
- **GRAVE (datos):**
  - En Yahoo, el cierre diario de forex ≈ la apertura (foto de las 00 UTC); máximos y mínimos sí son buenos.
  - Con HistData, C+ acierta 70–75 % en forex. El "72 %" sale también en ETH y en forex con HistData.
  - Sin el forex roto, la reversión queda así: R+ ≈ base (43 frente a 44) y R− entre 7 y 10 puntos por debajo.
- **MEDIO:** el acierto de C+ sale casi todo de que el cierre queda pegado al máximo.
  - Frente a días a la misma distancia del máximo: 69,4 frente a 66,6 %.
  - El cierre de t+1 no va a favor: 51,2 frente a 53,1 %.
- **LEVE:**
  - Se cobra el swap de una noche a una operación intradía (no cambia nada).
  - La base mezcla mercados (−1 punto).
  - El oro tiene 30 velas planas en 2019.
- **Veredicto:** se mantiene, NINGUNO PASA. Lecciones 16 y 19 corregidas; lección 20 nueva.
- **PENDIENTE:** los estudios diarios anteriores (diario A, B1, T1/T2) usaron cierres de forex de Yahoo. Hay que revisar si su parte de forex está afectada.

## "Scalping de Alex Plaza" — Murphy, 18-dic-2026
- **Persona:** no identificada en fuentes públicas (6 búsquedas con variantes). Puede ser un perfil pequeño de redes o un nombre mal recordado. Se pide el enlace a la dueña.
- **Estrategia y libros:** no hay ninguna fuente que describa sus reglas; no se inventan.
- **Clásicos citados** (solo reseñas, no leídos enteros): Volman, *Forex Price Action Scalping* (2011), y Brooks, *Trading Price Action* (2012).
- **Evidencia sobre el scalping minorista:**
  - ESMA: entre el 74 y el 89 % de las cuentas de CFD pierden.
  - Brasil: el 97 % de los day traders con más de 300 días pierde.
  - Taiwán: menos del 1 % gana de forma persistente.
- **Cuenta de 10 $:** un stop del 1–2 % en EUR equivale a 1–2 pips, igual o menor que el spread. Ya se midió que en 5m/3m el spread se lleva entre el 43 y el 108 % de 1R.
- **Borrador de plantilla** de reglas en espera de la fuente.

## Mapa de liquidez — Murphy, 18-dic-2026
- **Probado:**
  - Los stops y TP se agrupan en números redondos, y al cruzarlos la tendencia se acelera durante horas, no días (Osler 2003/2005, NY Fed).
  - Las cascadas de liquidaciones en cripto existen (10-oct-2025: más de 19.000 M$).
- **No probado / marketing:** que el precio "va a buscar" las manchas del mapa de calor. Coinglass, Hyblock y Kingfisher son modelos sin fórmula publicada. Bookmap tiene liquidez falsa (spoofing), y en los CFD de Vantage no hay libro real.
- **Posicionamiento en forex:** el COT da resultados mixtos y sale con retraso; el sentimiento de los brokers solo tiene estudios de los propios brokers.
- **Datos accesibles:**
  - Binance `metrics` de BTCUSDT (interés abierto, ratios largo/corto, cada 5 min) desde 2020-09.
  - `bookDepth` desde 2023.
  - `liquidationSnapshot`, solo de forma parcial.
- **Borradores de prueba** (sin aprobar):
  - H1: mapa propio de liquidaciones en BTC a partir del interés abierto, frente a la tasa base a la misma distancia.
  - H2: Osler en EURUSD, números redondos frente a no redondos.

## Sterling Terminal / Alex Plaza — Murphy, 18-dic-2026
- **Qué es:** "Terminal cripto de la comunidad de Alex Plaza". Gratis, pero para entrar hay que abrir una cuenta en LBank con su enlace y depositar ≥ 100 $: modelo de afiliado.
  - Dice ser cofundador de Wavion Capital; no confirmado.
  - Su mapa de liquidaciones usa carteras públicas de Hyperliquid y un modelo de interés abierto.
- **Sin pruebas:** no hay historial auditado, rastro público del "Reto 1K a 10K", reseñas independientes ni método publicado.
- **Advertencias de reguladores:**
  - LBank: FSA de Japón (2024), OSC de Ontario y CNMV.
  - Bitunix: lista negra de la AMF de Francia (2025).
  - Los bonos de Bitunix no se pueden retirar; empujan a operar más volumen.
- sterlingterminal.com no se pudo abrir desde la red de la sesión (solo fragmentos del buscador).
- **Medición del "imán":** en curso (preregistro_iman_liquidez.md).

## Imán de liquidez, medido (Aronson, 18-dic-2026), una pasada, datos completos de Binance metrics 2020-09 → 2026-12
- **P1 "siempre va allá":** el imán se toca el 51 % (decidir) y el 44 % (examen), frente a una base de 51 % y 43 % (+0,1 y +0,9 pt). NO PASA.
  - Auditado (Prado): con el espejo realmente vacío, −2,1 y +3,0 pt; con un nivel vacío del mismo lado a ≤ 0,1 ATR diario, −3,3 y −2,7 pt. NO PASA.
- **P2, primero el imán mayor:** +2,2 pt sobre la base de distancias en los dos períodos (p 0,005 y 0,025). NO PASA (se pedían +5).
- **P3, operable:** −0,045 R en decidir y −0,017 R en examen (bruto ≈ +0,02 R, no significativo, t ≈ 1,05); 0 de 3 años positivos en examen. NO PASA.
- **Veredicto:** el mapa queda como forma de leer (lección 26). Límite: el mapa es nuestro, basado en el interés abierto; no es el de Sterling.

## Revisión del forex diario con HistData (Aronson, 18-dic-2026)
- **Fuente:** HistData de 1 minuto, corte a las 22 UTC; examen de forex hasta el 13-nov-2026. El cierre de Yahoo está roto desde 2011 (antes coincide).
- **Ningún veredicto cambia:**
  - A: total +0,001 R, forex −0,19 R.
  - B1: total p100, pero con coste doble −0,22 R, 4/9 mercados y −0,07 R sin las 5 mejores → sigue suspendiendo; sin activar, pendiente de Prado.
  - T1 y T2: igual que antes.
  - El forex pierde en las 4 pruebas: los datos malos no explicaban la pérdida.
  - B2 no queda afectado (usó HistData).
- **⚠️ AFECTA AL BOT:**
  - ballena_torneo.py, regla X1 "Forex IBS diario" (avisa por Telegram): el IBS usa el cierre diario de Yahoo, que está roto, y su validación (estudio_forex/2) usó esos mismos datos. La validación NO es fiable.
  - ballena_analista.py (tendencia 1D, momentum, intermercado), bot_pro.py, ballena_liquidez.py, ballena_rango.py y brujula.py también piden el diario de Yahoo para forex; el efecto es menor.
  - williams.py no queda afectado (construye el diario con 1H).
- **Pendiente del sí de la dueña:** pausar los avisos de X1 (avisar=False, sin borrar) y revalidarlo con HistData.

## Mapas de liquidez en vivo: proveedores (Murphy, 18-dic-2026)
- **Solo cripto.** Ofrecen "rangos de mirada atrás" (12 h → 1 año), no temporalidades del gráfico.
  - CoinGlass: estimado; web gratis limitada, Prime ~28 $.
  - CoinAnk: app nativa de iPhone gratis.
  - CoinMarketCap: mapa de BTC gratis con datos de Hyperliquid.
  - Hyperdash: liquidaciones reales de Hyperliquid, 5m/15m/1h/1d, gratis en la web.
  - Hyblock y Kingfisher: estimados, de pago.
  - TradingLite y Bookmap: libro de órdenes.
  - Scripts de TradingView: solo líneas teóricas.
- **Forex, oro e índices en CFD:** no hay mapa, porque es un mercado OTC sin libro central.
  - Lo más parecido: el libro de OANDA (con retraso), el sentimiento de Myfxbook (gratis), el COT semanal y Bookmap con futuros del CME (de pago, escritorio).
- **API gratis para el bot en el futuro:** Coinalyze.
- Recordatorio: medido, el mapa no predice la dirección; solo sirve para leer.

## Sterling Terminal: capturas de la web que mandó la dueña (18-dic-2026)
- **"Estrategia de scalping de Alex"** = una calculadora de riesgo:
  - Se riesga 4 % de la cuenta con 1–9x, 3,5 % con 10–19x, 3 % con 20–39x, 2,5 % con 40–59x y 2 % con 60–100x.
  - Ejemplo: 1.000 USDT, margen 100 a 50x → posición de 5.000, SL a 0,38 % del precio, pérdida máxima de 25 USDT.
  - TP "en las zonas de alta fiabilidad de 1 h" (su mapa).
  - La regla de ENTRADA no se muestra ("en Formación").
- **Señales e informes:** "PRÓXIMAMENTE / PRONTO"; las señales son un "ejemplo ilustrativo" (BTC 96.420 con BTC real ~45.000).
- **Lectura del equipo:**
  1. Arriesgar un 2–4 % por operación es 2–4 veces nuestro 1 %.
  2. Un SL de 0,38 % en BTC (~170 $ con BTC a 45.000) queda dentro del ruido de 15m–1h (lección 22).
  3. El TP en las zonas del mapa ya se midió: no da ventaja (P3, imán de liquidez).
  4. **En Vantage, con 10 $ y 0,01 de BTC:**
     - Arriesgar el 2,5 % (0,25 $) obligaría a un SL de 25 $, que es casi igual al spread (20 $).
     - Su SL de 0,38 % (~170 $) costaría ~1,7 $, el 17 % de la cuenta.
     - No es aplicable.

## Ray Dalio, *Principios para enfrentar el nuevo orden mundial* (Murphy, 18-dic-2026; resúmenes públicos, no el libro entero)
- **Ideas:**
  - Gran Ciclo de ~250 años con 3 fuerzas: deuda y dinero, orden interno y orden externo.
  - 8 indicadores de poder; la moneda de reserva es lo último que se pierde.
  - La deuda se "monetiza": se imprime dinero y la moneda se devalúa.
  - Ciclo interno en 6 etapas. En 2026 sitúa a EE. UU. en la etapa 5 (hay una fuente que dice 6; no resuelto).
- **Activos:**
  - El oro, como dinero sin contraparte, es "la 2.ª moneda de reserva" (ene-2026); sugiere tener un 10–15 %.
  - Bonos y efectivo, lo peor cuando se monetiza.
  - BTC: tiene ~1 %, pero prefiere el oro.
- **Críticas:** determinismo, método opaco y sin prueba independiente, posible sesgo pro-China, predicciones sin fecha (avisa del dólar desde 2020).
- **Uso para el equipo:** contexto de fondo de años, no señal diaria. Nunca operar a corto una tesis de décadas.
- **Borrador de hipótesis (sin medir):** ¿la correlación oro–DXY de 120 días es menos negativa desde el 24-feb-2022 que en 2010–2021?

## X1 "Forex IBS diario" revalidada con HistData (Aronson, 18-dic-2026): NO ES VÁLIDA
- Reproducción fiel con Yahoo: 2010-19, +0,089 R (n=670); 2020-hoy, +0,246 R (n=448).
- Con HistData (corte 22 UTC), en los 17 pares nuevos:
  - 2010-19: −0,118 R (p 0,74, 6/17 pares positivos).
  - 2020-hoy: −0,154 R (p 0,95, 2/17).
  - En los 21 pares del bot, 2020-hoy: −0,163 R (3/21). Pierde con los dos costes.
- **Causa:** el "cierre" diario de forex de Yahoo es en realidad el cierre del día ANTERIOR (correlación 0,93–0,95). El IBS medía la apertura, y la regla compraba cerca de un mínimo que aún no había ocurrido: miraba al futuro sin querer.
- **Decisión:** X1 sigue en silencio (X1_AVISA = False) y queda marcada como no válida en el código.
- **PENDIENTE:** revisar otros estudios o reglas validados con el diario de forex de Yahoo (estudio_forex*, bot_pro Tortugas/MaxHist, brujula, ballena_rango…). Pueden tener el mismo fallo.

### Auditoría de Prado del imán (18-dic): código propio, mapa idéntico, no mira el futuro; P2 confirmada con una simulación (+2,4 y +2,0 pt). Veredicto: se mantiene, NINGUNA PASA.

## Auditoría de reglas que usan el diario de forex de Yahoo (18-dic-2026, Aronson)
- Defecto confirmado con HistData (corte 22 UTC, 5 pares, 2015-hoy): apertura, máximo y mínimo correctos (corr 0,89–0,97); el CIERRE es el del día anterior (0,93–0,95).
- Ninguna regla que avisa hoy por Telegram depende del cierre roto. La única grave era X1 (ya en silencio e inválida).
- Tortugas USD/JPY (bot_pro, activo si bot.yml está encendido) es leve: usa máximos/mínimos. Revalidada sin cambiar la regla: 2012-19 Yahoo +0,18R (n=89) vs HistData +0,19R (n=88); 2020-hoy +0,08R (n=76) vs +0,14R (n=74). No mira el futuro.
- W30 (williams.py) arma el diario con 1H: bien.
- Arreglo mínimo propuesto, SIN aplicar (espera el sí de la dueña): diario de forex armado desde 1H con corte 22 UTC en `ballena_dorada.velas_yf` y `bot_pro._obtener_red`, con flag `FX_DIARIO_DE_1H` para volver atrás. Detalle en investigacion/audita_fx_yahoo/.

## Oro vs dólar, preregistro Dalio (18-dic-2026, Aronson) — NO pasa
- Desviación: Yahoo dio 429 (sin falsear User-Agent), así que el dólar = EURUSD invertido de HistData (corr 0,936 con DXY 2015-22). Oro = GC=F diario. B termina el 13-nov-2026 (HistData).
- H1 (mediana corr. móvil 120d): A −0,315 → B −0,341; dif −0,027, IC95 [−0,181; +0,029]; se pedía ≥ +0,15 → NO.
- H2 (% días ambos suben): 20,2 % → 21,1 %; +0,9 pp, IC95 [−2,2; +3,8]; se pedía ≥ 3 → NO.
- Descriptivo: beta oro/dólar −0,49 (A) → −0,84 (B); correlación negativa todos los años 2010-2026.
- Lectura: tras las sanciones a Rusia el oro NO se despegó del dólar día a día; subió mucho en 2023-25 por otras causas. Contexto, no regla. Repetir con DXY ya no sería a ciegas.

## Tony Zagan (18-dic-2026, Murphy) — sin reglas públicas, no medible aún
- Identidad (~90 %): trader en español de OPCIONES BINARIAS a 1 minuto en IQ Option (Telegram @tonyzagantrading). Vende curso gratis "PLAN TONYZAGAN" y sesiones; probable afiliado (no confirmado).
- Sin historial auditado; "top 1 mundial" autodeclarado; reseña de Coinspot: cifras no reproducibles, sin precio ni SL publicados. Críticas en TikTok no verificadas.
- IQ Option no vigilado por la Superfinanciera (según fuentes secundarias); binarias con alerta CFTC/SEC y prohibidas a minoristas en la UE.
- Técnica: "el orden de los pares, velas de 1 minuto" (probable lectura de colores de velas). Reglas exactas NO encontradas → no se preregistra. Falta transcripción de la clase.
- Si incluye martingala/"gale", no se implementa. Detalle y plantilla de preregistro en investigacion/tony_zagan_fuentes.md.

## Arreglo aplicado: diario de forex desde 1H con corte 22 UTC (18-dic-2026, aprobado por la dueña)
- `FX_DIARIO_DE_1H = True` en ballena_dorada.py (velas_yf) y bot_pro.py (_obtener_red). False vuelve al diario de Yahoo. Si la 1H falla, vuelve solo al diario de Yahoo.
- Prueba real EURUSD vs HistData: cierre nuevo mediana 4,9 pips (corr. retornos 0,993) vs Yahoo 1d 27 pips (corr 0,053).
- Tests: 343 pasan (18 nuevos en tests/test_fx_diario.py); único fallo preexistente test_ronda_jefa_completa.
- Límite: historia de forex diaria ~729 días (Yahoo 1H). Backtest de bot_pro sigue cortando a 00 UTC (sin tocar).

## Mapa de liquidez en vivo (18-dic-2026, Aronson)
- mapa_liquidez.py: `--tf` (1m,5m,15m,1h,4h,1d,all), `--json`, `--mercados`; capa B ahora Hyperliquid (respaldo Kraken Futures). Sin argumentos da igual que antes. +SOL, XRP.
- docs/mapa.html (GitHub Pages): cripto en vivo en el navegador (Binance → Hyperliquid); forex/oro/índices desde la rama `datos-mapa` (workflow mapa-vivo.yml cada 15 min).
- Herramienta visual: el imán no mostró ventaja (lección 26). Modelo de liquidaciones de Hyperliquid (OI repartido por volumen) es estimación sin validar.

## Camino hacia la liquidez (18-dic-2026, Aronson; preregistro 66fffdc) — examen abierto una vez 23:11 UTC
- Controles: mapa 500/500 idéntico; datos recortados 1000/1000; etiquetas independientes 200/200. Oro fuera (años incompletos). 2.334.259 instantes.
- Y1 (qué lado primero): contexto +0,76 % log-loss en examen (<1 %) → NO PASA. Y3 (directo o retroceso): +0,96 % → NO PASA.
- Y2 (barrido-vuelta vs ruptura): +1,55 % (IC inf 1,14 %), AUC +0,021, 26/26 mercados, 4/4 años → PASA DESCRIPTIVO. Con niveles al azar mejora igual (1,65 %): es contexto (compresión, ATR diario, día, rango de Asia), no liquidez.
- Minería: 50.892 reglas; 10 al examen, 9 mantienen signo; todas pierden dinero.
- Operables O1 −0,106 R, O2 −0,087 R (0/4 años), O3 sin operaciones → NINGUNA PASA. DSR 0.
- 15 desviaciones declaradas (spreads sin revisar en MT5, definiciones abiertas). Código y resultados en investigacion/camino_liquidez/. Pendiente: auditoría de Prado.

## Prueba de humo del motor (19-dic-2026, Aronson-B) — SUPERADA
- Regla trivial: EURUSD 1H 2018, SMA10×SMA30, SL 20 / TP 40 pips, sin filtros. 198 trades, 33,8 % acierto (empate 2:1 = 33,3 %), bruto +2,04 R, coste 22,02 R (0,111 R/trade), neto −19,98 R.
- Motor del estudio vs simulador propio desde cero: 198/198 idénticos (179/179 con el filtro 21-24 UTC). Primer y último trade verificados a mano con velas 1m.
- Observaciones (baja): filtro 21-24 UTC está dentro del simulador (declararlo); coste por noche = 1 spread por cada 21:00 (aprox. conservadora del swap); en O1 sin R fijo, R de largos ≈1,2 pips mayor. Ninguna cambia veredictos.

## Rachas de 3-4 velas del mismo color (19-dic-2026, Aronson; preregistro 0a3e0c6) — examen abierto una vez 02:17 UTC
- Controles: futuro 1040/1040; velas agregadas 624/624; revisión visual 10/10; código congelado 8/8 sha.
- P1 (más giro que la base): efecto +0,5 a +1,2 pt en examen; solo 15m N=4 (+1,17 pt, 22/26 mercados, 3/4 años) PASA DESCRIPTIVO; la curva de rachas 1-8 sube suave, 3 o 4 no tienen nada especial. Cripto da efectos mayores.
- P2: 48 combinaciones (1m/3m/5m/15m × V1/V2/V3 × contra/favor × N): ninguna pasa DECIDIR; todas negativas en los 3 bloques; bruto contra +0,01/+0,05 R; coste 0,5-2,7 R (V2 decenas de R por SL diminuto).
- Binaria: acierto 48-52 % (<52,6 % necesario).
- Desviaciones: control azar vs base >0,3 pt en DECIDIR 1m (mezcla horaria, no código); revisión visual por Aronson; spreads sin MT5.

## Tres regímenes + embudo (19-dic-2026, Aronson; preregistro 922966b) — mueren todas en E2; examen NO abierto
- E0 9/9 a mano, truncado 1000/1000; E1 9/9 pasan; E2 0/9 (H-T bruta −0,013, H-R −0,059 t −3,3, H-V +0,052 bruta / −0,039 neta). Dentro−fuera del régimen negativo en las 9.
- Walk-forward en sombra 2019-22: todas negativas los 4 años. Monte Carlo con $10: P(ruina ≤5 $) 90-99,7 %.
- Diagnóstico: MERCADO + COSTE (no código, no datos). 2023-2026 sigue intacto.
- Avisos sin efecto en el veredicto: gemela H-V R2 t=3,4 en VALIDAR (artefacto de construcción), caída H-T 2019 > p95 MC. Corrección de un fallo del MC de la cuenta $10 (anotada).

## Indecisión → fuerza → continuidad (19-dic-2026, Aronson; preregistro 6578861) — 0/16 pasan E2; examen NO abierto
- Controles: humo del detector 20/20, futuro 1000/1000, velas 800/800, base vs azar ≤0,0004 ATR; revisión visual por Aronson.
- P1: 0/8 pruebas pasan. Vela tras la fuerza revierte (−0,08 a −0,01 ATR); con indecisión ≈ sin indecisión.
- P2: 16 combinaciones, todas E1 sí / E2 no; neta −0,09 R (4H) a −0,57 R (5m). Nunca supera al control sin indecisión.
- Error de código v1→v2 (SL dentro del spread salía al nivel del SL): corregido en indec.py, todo repetido, N=41. Revisar si afecta a investigacion/tres_regimenes/codigo/motor.py en SL muy cortos (en 4H con SL 2 ATR no debería). Alerta residual de la gemela en 5m (construcción de la gemela; no afecta a la regla).

## Confluencia v7.0 (indicador TradingView "Mapa Jefa") — 19-dic-2026
- Aronson: port fiel a Python (`investigacion/confluencia_v7/codigo/v7.py`) + versión independiente (`v7_b.py`). E0 pasa: 0 diferencias en señales (EURUSD 1H, GBPJPY 15m, BTC 4H), sin mirada al futuro (10 cortes), 4 señales verificadas a mano.
- Conteo de señales en DECIDIR (sin resultados): 15m 62.264 · 1H 16.768 · 4H 4.859.
- Borrador de prerregistro: `investigacion/preregistro_confluencia_v7.md`. Pendiente: revisión visual de 10 casos (paso 4b) y respuestas de la dueña a 8 preguntas. No se ha medido nada.

## Examen del 3 en 1 (27-dic-2026) · reglas fijadas antes de ver números
- **Qué:** 7.507 Buy/Sell reales de 15m y 1h (24-dic-2025 a 24-dic-2026) en oro, BTC, ETH, EUR/USD, GBP/USD y USD/JPY, con el código del bot. SL del último giro, objetivo 3R, salida en velas de 1m, neto de spread (forex y oro: spread estimado; sin swap).
- **Todas:** estudio +0,022R (n=4.958), examen −0,014R (n=2.478). **De color:** −0,052R y +0,129R. **Grises:** +0,045R y −0,061R. **Estiradas:** +0,050R y −0,063R. Ningún grupo gana en las dos partes: **no aprueba**, queda en empate.
- **POSIBLE COMPRA/VENTA:** solo 5 en un año, no se puede medir.
- **Pista sin demostrar** (corte no fijado antes): de color en 1h, +0,129R (n=226) y +0,263R (n=112), con intervalos que incluyen pérdidas. Hay que seguirla con datos nuevos.
