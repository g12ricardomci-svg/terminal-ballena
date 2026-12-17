# Prado · Revisión PREVIA de "entrar al INICIO de la tendencia"
17-dic-2026 · Documento: `investigacion/criterios_duena.md` (borrador). No se ha medido nada: ni R, ni ganancias.

## Veredicto
**RECHAZO el borrador como base para medir tal como está.** No porque la idea sea mala, sino porque hoy
la prueba nacería viciada: 3 criterios miran al futuro, hay ~20 perillas sueltas y los 10 casos que la
enseñaron ya están "gastados". Se puede medir **solo si se cumplen las condiciones del final**.

| # | Punto | Marcador |
|---|---|---|
| 1 | Mirada al futuro | ❌ 3 de 8 criterios la tienen |
| 2 | Grados de libertad | ❌ ~20 perillas, 0 fijadas por la dueña |
| 3 | Sesgo de la revisión visual | ❌ sin separar enseñanza / examen |
| 4 | Rival al azar | ⚠️ no definido (abajo queda definido) |
| 5 | Dardos | ❌ ~13 pruebas hoy; hace falta datos nuevos |
| 6 | Riesgo con $10 | ❌ oro y BTC no caben en el 1 % |

---

## 1 · Mirada al futuro ❌
La trampa de fondo: **"el inicio" de una tendencia solo se ve hacia atrás.** En los casos de William la
dueña vio dónde empezó porque ya veía la bajada entera. En el momento, un "inicio" y un barrido que falla
se parecen. La regla tiene que decidir con lo que había, no con lo que pasó.

Criterios que hoy necesitan velas que aún no existen:
- **Rango (1):** si se dibuja "el lateral" mirando el gráfico completo, se elige a posteriori.
  → El rango se calcula SOLO con las N velas cerradas antes de la vela de ruptura.
- **Último máximo / mínimo (3):** un pivote de k velas a cada lado se confirma k velas después.
  → Un pivote solo existe desde la vela en que se confirma (t + k), nunca desde su vela.
- **Aceptación (4):** "no vuelve al rango" es un juicio sobre el futuro.
  → Se fija como prueba cerrada: durante todo el retroceso, ningún CIERRE dentro de la mitad del rango.
  Se comprueba vela a vela; si ocurre, la señal muere en ese momento.
- **Piso del retroceso (5-6):** el piso solo se sabe cuando el precio ya se dio vuelta. "Entrar junto al
  toque" = comprar el mínimo exacto = mirar al futuro.
  → Entrada a la APERTURA de la vela siguiente a la 2.ª vela de rechazo cerrada. El SL va detrás del
  mínimo del retroceso conocido en ese momento. (Si se quiere orden límite, se prerregistra aparte y
  se cuentan las que no se llenan.)
- **Confirmación posterior (8):** máximos y mínimos crecientes ocurren DESPUÉS de entrar.
  → Fuera de la regla de entrada. Como mucho sirve para gestionar, y eso sería otra prueba.
- **Trampa de temporalidad mayor (7):** solo con la última vela 4H/diaria CERRADA, nunca la que está en curso.
- **Volumen "si hay, mejor" (3):** o se exige o no se usa. "Opcional" es una bifurcación escondida.

Control obligatorio: el script recorta los datos en la vela de entrada y repite la señal. Si con datos
recortados no sale la misma entrada, hay mirada al futuro. Prueba en el 100 % de las señales.

## 2 · Grados de libertad ❌
Perillas libres en el borrador (cuenta de Prado):

| Pieza | Perillas | Nº |
|---|---|---|
| Rango | nº de velas (12), ancho (2 ATR), período ATR | 3 |
| Ruptura | ¿techo del rango o último máximo?, k del pivote | 2 |
| Impulso | velas (1-4), recorrido (1,5 ATR), cuerpo (60 %) | 3 |
| Aceptación | qué cuenta como "volver adentro" | 1 |
| Retroceso | 61,8 %, mitad del rango, espera máxima (¡falta!) | 3 |
| Rechazo | nº de velas (2), mecha ≥ cuerpo | 2 |
| Barrido / volumen | ¿se exige o no? | 2 |
| Gestión | colchón del SL, TP 3R, SL mínimo | 3 |
| Terreno | temporalidad, mercados, horario | 3 |
| **Total** | | **~22** |

- **Se pueden fijar las 22 ANTES de ver datos:** 19 con los números de Graham y convenciones del equipo
  (ATR 14, SL mín. 0,5 ATR, TP 3R ya decidido hoy); 3 (temporalidad, mercados, horario) solo los puede
  dar la dueña. Los "opcionales" se quitan (barrido y volumen = no se usan).
- **Riesgo si se afinan:** con 3 valores por perilla hay 3²² combinaciones. Afinar solo 5 = 243 variantes;
  alguna saldrá brillante por suerte. Es lo que pasó hoy con el delta: una isla, no una meseta.
- **Propuesta:** todo fijo en el prerregistro. Sensibilidad pequeña y declarada antes: solo 3 perillas
  (ancho del rango, recorrido del impulso, hondura del retroceso), un paso arriba y uno abajo, de una en
  una = 6 variantes. No eligen nada: solo deben tener el MISMO signo que la versión central.

## 3 · Sesgo de la revisión visual ❌
- Los 10 casos de William (KuCoin, sep-2025 → dic-2026) ENSEÑARON los criterios. No pueden examinarlos.
- **Enseñanza:** todo lo ya usado hoy = KuCoin/Binance dic-2024 → dic-2026 (BTC, ETH, oro) + Yahoo.
  Aquí se dibuja, se corrige y se afina lo que haga falta.
- **Examen:** Binance 2019 → nov-2024, BTC y ETH. Nunca tocado. Se usa UNA vez, con la regla congelada.
- **Revisión a ciegas (en enseñanza):** 20 gráficos cortados en la vela de entrada (como ya se hizo):
  10 de la regla + 10 del rival al azar, mezclados, con semilla fija, sin decir cuál es cuál ni el resultado.
  La dueña marca sí / no / dudo. Pasa si regla ≥ 7 de 10 "sí" Y al menos 3 "sí" más que el azar.
- Si tras corregir la regla se vuelve a revisar, son 20 gráficos NUEVOS (otros días). Ningún gráfico ya
  visto cuenta dos veces.
- Cada cambio de regla se apunta con su porqué y su fecha. El código se congela (copia con fecha y hash)
  antes de tocar el examen.

## 4 · Rival al azar ⚠️ (queda definido aquí)
La idea dice: "entrar en el piso del primer retroceso es mejor que entrar en cualquier momento de la
misma tendencia". El rival justo prueba eso:
- **Rival A (principal):** por cada señal real, misma ruptura aceptada, mismo mercado, misma dirección;
  la entrada se sortea en una vela al azar entre el cierre del impulso y la espera máxima prerregistrada.
  Mismo SL en ATR que la señal real, mismo TP 3R, mismos costes, mismo horario. 1.000 sorteos, semilla fija.
- **Rival B (secundario):** entradas al azar en los mismos días, mercado, horario y dirección, sin ruptura.
  Dice si "la tendencia que nace" aporta algo por sí sola.
- Se informa el percentil de la regla frente a cada rival. Sin quitar duplicados no hay rival válido.

## 5 · Los dardos ❌
- Hoy: ~13 pruebas × 2 mitades (más de 60 en días anteriores). Un ≥ p97 por suerte ≈ 55 %.
- **Umbral de aprobación más estricto (todo a la vez, en el examen 2019 → nov-2024):**
  1. Frente al Rival A: ≥ p99 (Bonferroni para ~25 pruebas sería p99,6; p99 es el mínimo).
  2. Media > 0 con spread doble.
  3. Positiva en BTC y en ETH por separado, y en al menos 4 de los 6 años.
  4. Sigue > 0 sin las 5 mejores operaciones.
  5. Las 6 variantes de sensibilidad con el mismo signo.
  6. n mínimo en el examen fijado antes (propongo ≥ 100); si no llega, "sin veredicto", no "aprobado".
- Si suspende: se archiva. No se rescata con un filtro nuevo después de ver los números.
- Pendiente: esos datos aún NO están descargados (en `scratchpad/bn` solo hay dic-2024 → dic-2026).
  Hay que confirmar acceso a data.binance.vision. **Oro no tiene datos sin tocar:** el oro queda
  "sin examen" aunque se dibuje en la enseñanza.

## 6 · Riesgo para la cuenta de $10 ❌
Fuente: `scratchpad/kc_vol/*.pkl` (KuCoin 5m, ATR 14, mediana últimos 60 días; oro = PAXG sin fin de
semana). $ con 0,01 lote según `williams.py` VALOR_001 (oro 1,0/punto, BTC 0,01). Contratos SIN CONFIRMAR
con Vantage. Solo tamaño del SL: no hay resultados de operaciones.

| Temporalidad | Oro 1 ATR | BTC 1 ATR |
|---|---|---|
| 5m | $3,2 | $1,1 |
| 15m | $6,7 | $2,1 |
| 30m | $10,2 | $3,1 |
| 1h | $15,3 | $4,7 |

El SL "detrás del piso" suele ir de 0,5 a 1,5 ATR (piso + colchón). Con SL mínimo 0,5 ATR:
- Oro 30m: $5,1 a $15,3 → del 51 % a toda la cuenta. Oro 5m: $1,6 a $4,8.
- BTC 30m: $1,6 a $4,7. BTC 5m: $0,5 a $1,6.
- 1 % de $10 = **$0,10**; 0,5 % = $0,05. **Ninguno cabe**, ni en 5m. Solo ETH ($0,02-0,25) se acerca.
- Ojo: entrar "junto al toque" empuja a SL diminutos; hoy ya se vio que eso infla la R. El suelo
  de 0,5 ATR se mantiene, y en 1-5m el spread se come la operación: costes obligatorios.

---

## Condiciones obligatorias para el prerregistro
1. La dueña confirma los 8 criterios y da temporalidad, mercados y horario por escrito ANTES de medir.
2. El criterio 8 sale de la entrada; barrido y volumen fuera (o se exigen, pero no "opcional").
3. Las ~22 perillas, escritas con su número. Incluir la espera máxima del retroceso, que falta.
4. Entrada a la apertura tras la 2.ª vela de rechazo cerrada; rango, pivotes y 4H solo con velas cerradas.
5. Prueba de recorte de datos en el 100 % de las señales.
6. Enseñanza = dic-2024 → dic-2026 (ya usado). Examen = Binance 2019 → nov-2024, BTC/ETH, una sola vez.
7. Revisión a ciegas 10 regla + 10 azar, cortada en la entrada, antes de cualquier número. ≥ 7/10 y +3 sobre el azar.
8. Rival A y B definidos como arriba, con semilla fija.
9. Umbral: p99 frente al Rival A + los 6 requisitos del punto 5. Sin filtros nuevos a posteriori.
10. Limpieza de errores ya cometidos hoy: sin duplicados (mismo mercado y hora), sin oro en fin de semana,
    sin BTC/ETH repetidos entre fuentes, SL ≥ 0,5 ATR, spread incluido, contar los pares BTC/ETH a la
    misma hora como n menor.
11. Apuesta de Aronson escrita antes. Prado audita después; Aronson no valida su propio resultado.
12. Aunque apruebe: con $10 y 0,01 lote no es operable en oro ni BTC. Se decide antes qué mercado
    sería real (ETH o ninguno) o si solo va a papel.

Nada de esto toca el bot. Decide la dueña.
