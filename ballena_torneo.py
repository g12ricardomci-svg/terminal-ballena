# -*- coding: utf-8 -*-
"""
🏆 TORNEO EN PAPEL (pedido del usuario, 10-dic-2026: "hazlo con todo lo que hemos probado, todas las técnicas").
Todas las reglas que pasaron por el laboratorio se siguen EN VIVO, sin dinero y en silencio, en los mercados del
escáner. Cada regla quedó FIJA de antemano (no se ajusta nada mientras corre: eso sería volver a hacer trampa).
  - Cada señal abre una operación de papel: entrada al cierre de la vela, SL y TP de su regla. Se sigue vela a vela:
    primero TP o SL (si una vela toca los dos = SL), máximo 96 velas. Se resta el spread y el slippage.
  - GEMELA AL AZAR: cada operación tiene una gemela en la MISMA vela con la dirección a la suerte. Si la regla no le
    gana a su gemela, no tiene ventaja (es el control del azar del laboratorio, ahora en vivo).
  - Un marcador al día por Telegram: expectativa, % de aciertos, profit factor, drawdown y la gemela al azar.
Esto es el "forward testing" de la guía de backtesting: la prueba que no se puede trucar, porque el futuro no existe aún.
"""
import numpy as np
import pandas as pd

import ballena_escaner as be

SLIP = 0.05                 # slippage ida y vuelta en ATR (x3 con velas agitadas), como el laboratorio
MAX_VELAS = 96
ESPERA = 24                 # velas mínimas entre dos entradas de la misma regla y mercado
HORA_MARCADOR = 22          # UTC: el marcador diario sale después del cierre de Nueva York
INICIO = "10-dic-2026"

ESCALERAS = {
    "A": dict(base="15min", tf="15m", plan="1h", zona="12h", clima=("1D", "2D")),
    "B": dict(base="1h", tf="1h", plan="4h", zona="2D", clima=("4D", "8D")),
}
PINE = ("pine", "pine", "fuerte o envolvente", "ambos", 20, "plan", "pine")
BOT = (2, True, 3, "giro", "bot", "bot", "ambos")
F6 = ("a favor", "pine", "fuerte o envolvente", "tendencia", 30, "3R", "2ATR")
# Las reglas del torneo: las del bot y del panel, y las MEJORES de cada laboratorio (aunque no pasaron el examen:
# justamente el torneo en vivo dirá si eran ventaja o suerte). Nada se cambia mientras corre.
REGLAS = {
    "F1": dict(nom="🧭 Fractal ×4: tendencia + clima a favor, SL 2 ATR (hipótesis)", tipo="fractal", esc="B",
               v=("a favor", "obligatoria", "fuerte o envolvente", "tendencia", 20, "3R", "2ATR")),
    "F2": dict(nom="🧭 Fractal ×4: la mejor del laboratorio", tipo="fractal", esc="B",
               v=("a favor", "obligatoria", "fuerte o envolvente", "tendencia", 20, "plan", "pine")),
    "F3": dict(nom="🧭 Fractal ×4: regla del panel (Pine)", tipo="fractal", esc="B", v=PINE),
    # 🧭 F4 AVISA (pedido del usuario, 11-dic-2026: "deja solo las reglas validadas y el F4"): en 2026 +54,4R (n=111,
    # +0,49R por operación, p=0,01 vs gemela), sobre todo Ethereum y Oro. Elegida mirando el laboratorio: lote mínimo.
    "F4": dict(nom="🧭 Fractal exacto 15m: la mejor del laboratorio", tipo="fractal", esc="A", avisar=True,
               v=("pine", "pine", "cualquier giro", "tendencia", 40, "plan", "1ATR")),
    "F5": dict(nom="🧭 Fractal exacto 15m: regla del panel (Pine)", tipo="fractal", esc="A", v=PINE),
    "E1": dict(nom="🐋 Escáner 1H: regla actual del bot", tipo="escaner", tf="1h", v=BOT),
    "E2": dict(nom="🐋 Escáner 15m: regla actual del bot", tipo="escaner", tf="15m", v=BOT),
    "E3": dict(nom="🐋 Escáner 15m: la mejor del laboratorio (tendencia 4/4)", tipo="escaner", tf="15m",
               v=(2, True, 4, "sin giro", "3R", "1ATR", "tendencia")),
    "E4": dict(nom="🐋 Escáner 1H: barrido + envolvente (la mejor de 1H)", tipo="escaner", tf="1h",
               v=(1, True, 3, "patrón: barrido + envolvente (la foto)", "2R", "bot", "rebote")),
    # ✅ F6: la PRIMERA regla validada (estudio_f4, 10-dic-2026). Elegida SOLO con datos de 2024 → abr-2026 y examinada
    # UNA vez en lo nuevo: 155 operaciones, +0,15R por operación, PF 1,21, le gana a su gemela al azar (p=0,01), con
    # costes al doble. 8 de sus 10 hermanas también ganaron (meseta, no pico). Por pedido del usuario ("lo que quiero
    # es que podamos operar") esta SÍ manda avisos de entrada y de resultado por Telegram (avisar=True).
    "F6": dict(nom="✅ F6 Fractal 15m tendencia (VALIDADA en examen ciego)", tipo="fractal", esc="A", avisar=True,
               v=F6),
    # 🥇 ORO · COMPRAR EL CANSANCIO DENTRO DE LA TENDENCIA (estudio_retroceso, 11-dic-2026). Tendencia "triple" a favor
    # (EMA200 de 15m + EMA50 diaria + EMA50 de 4H) y un medidor de cansancio en contra → entrada al cierre, SL 2 ATR,
    # TP 3R. Las tres APROBARON los 3 periodos en el Oro (bloque viejo 2024-26, examen ciego abr→dic-2026 y el pasado
    # lejano 2021-24 que nunca se usó), con costes al doble y ganándole a su gemela al azar:
    #   O1 RSI2<5 ............ viejo +0,31R (n=402) · ciego +0,16R (n=173) · pasado +0,14R (n=436)
    #   O2 Williams %R(10)<-90  viejo +0,28R (n=527) · ciego +0,29R (n=226, p=0,002) · pasado +0,11R (n=622)
    #   O3 cierre fuera de la Bollinger(20,2) viejo +0,25R (n=319) · ciego +0,29R (n=120) · pasado +0,22R (n=313)
    # Por pedido del usuario ("Sii", 11-dic-2026) AVISAN por Telegram como F6. Son una sola idea con tres gatillos:
    # grupo="oro" → si ya hay una del grupo abierta en la misma dirección, la nueva NO repite el aviso.
    "O1": dict(nom="🥇 Oro cansancio · RSI2 (VALIDADA 3 exámenes)", tipo="cansancio", tf="15m", avisar=True, grupo="oro",
               mercados=("Oro (XAU)",), v=("rsi2", 5, 2.0, 3.0)),
    "O2": dict(nom="🥇 Oro cansancio · Williams %R (VALIDADA 3 exámenes)", tipo="cansancio", tf="15m", avisar=True,
               grupo="oro", mercados=("Oro (XAU)",), v=("wr", 10, 2.0, 3.0)),
    "O3": dict(nom="🥇 Oro cansancio · Bollinger (VALIDADA 3 exámenes)", tipo="cansancio", tf="15m", avisar=True,
               grupo="oro", mercados=("Oro (XAU)",), v=("bb", None, 2.0, 3.0)),
    # 💱 FOREX · IBS DIARIO EN TENDENCIA (estudio_forex + estudio_forex2, 11-dic-2026). Vela DIARIA cerrada pegada a su
    # mínimo (IBS < 0,1) con tendencia "triple" alcista (EMA200 de 48 días + EMA50 diaria pendiente 5 y 6) → compra al
    # cierre; al revés venta. SL 2 ATR · TP 3R. Regla FIJADA ANTES de mirar y probada en 17 pares NUEVOS nunca vistos:
    # 2010-19 +0,09R (n=670) · 2020-hoy +0,25R (n=447, p=0,0000 vs gemela) · 13 de 17 pares ganan · las 8 hermanas ganan.
    # Pedido del usuario ("Integra todo", 11-dic-2026): avisa por Telegram. Se sigue en los pares de FX_PARES (se
    # dejan fuera EUR/GBP, AUD/NZD y AUD/JPY, los que perdieron). Va aparte de la ronda normal: ronda_forex().
    "X1": dict(nom="💱 Forex IBS diario en tendencia (VALIDADA en 17 pares nuevos)", tipo="ibs_diario", tf="1d",
               avisar=True, grupo="forex", v=(0.1, 2.0, 3.0)),
    # 📈 ORO 1H · ADX (estudio_cursos.py, curso avanzado de InstaForex, 11-dic-2026). Empieza +DI > −DI con ADX > 20 y
    # subiendo, a favor de la tendencia triple (1H EMA200 + 4H + diario) → espera la vela de CONFIRMACIÓN a favor y entra
    # a su cierre. SL 2 ATR · TP 3R. Examen: viejo +0,53R (n=116) · ciego 2026 +0,62R (n=40, p=0,03) · pasado lejano
    # +0,00R (n=131, plano). Pedido del usuario ("Integra el adx", 11-dic-2026): avisa por Telegram, lote mínimo.
    # ⚡ SCALPING DEL TERCER TOQUE (clase de Delorrio Capital, pedido del usuario 11-dic-2026: "que me avise cuando se
    # cumpla, en temporalidad de 5"). EMAs 30/50/100 en armonía · toques 1 y 2 válidos a la EMA30 (sin cuerpo bajo la
    # 50 ni mecha en la 100) con impulsos que rompen con cuerpo · entrada en el toque 3 al romper con cuerpo la vela
    # anterior. SL tras el toque 3 · TP 2R. Reglas en delorrio.py (las mismas que el Pine). SIN EXAMEN todavía:
    # avisa por pedido del usuario y se mide en vivo (marcador propio).
    "D5": dict(nom="⚡ Delorrio 3er toque EMA 30/50/100 · 5m (sin examen aún)", tipo="delorrio", tf="5m", avisar=True,
               grupo="delorrio", v=(2.0,)),
    "D15": dict(nom="⚡ Delorrio 3er toque EMA 30/50/100 · 15m (sin examen aún)", tipo="delorrio", tf="15m", avisar=True,
                grupo="delorrio", v=(2.0,)),
    # 🎯 2.º TOQUE (estrategia tipo MasterYoel; el usuario la operó en vivo y USD/JPY dio +3R, 15-dic-2026). Pedidos:
    # "no se puede integrar al bot… que me lleguen al bot?" y "que descargue de 3 min para que el gatillo sea de 3".
    # Estructura 15m (1.er toque + impulso ≥ 2 ATR + vuelta a la zona 50–100 %) · gatillo en velas de 3m · SOLO a
    # favor del 4H. Reglas en segundo_toque.py. Datos reales (30 días, 18 mercados, gatillo 3m): TP 2R +0,14R/op ·
    # TP 3R +0,21R/op (n=1.273); en contra del 4H pierde. Se mide en vivo con su marcador. Lote mínimo.
    "S2": dict(nom="🎯 2.º toque · estructura 15m · gatillo 3m · a favor del 4H", tipo="segundo_toque", tf="5m",
               avisar=True, grupo="segundo_toque", v=(3.0,)),
    # 📉📈 WILLIAMS %R 30m a favor del 4H (pedido: "si el %R está en lo más alto y la tendencia bajista, señal; y al
    # revés" · "intégralo al bot"). Aviso 🟡 al tocar el extremo; entrada ✅ al salir del extremo + vela de giro.
    # Velas reales + spread: +0,29R/op con TP 3R (mitades +0,17/+0,46R). Solo 9 mercados (los 3 que perdían fuera).
    # Reglas en williams.py. Mensajes cortos (pedido: "claro, no tanta letra"). Lote mínimo, se mide en vivo.
    # 5️⃣ 16-dic: + confirmación con la EMA 50 de 5m (2 años de velas reales: +0,11R → +0,25R). Ver williams.py.
    # 📅 16-dic: + filtro del %R diario "no agotado" (nivel 12 pasa · nivel 20 = ⭐ FUERTE). Ver williams.py.
    # 🕐 16-dic: + filtro del %R en 4H (compra con 4H ≥ −30 · venta con 4H ≤ −70). Ver williams.py.
    "W30": dict(nom="📉📈 Williams %R 30m · sale del extremo + vela de giro · a favor del 4H · %R 4H a favor", tipo="williams",
                tf="30m", avisar=True, grupo="williams", v=(3.0,),
                mercados=("Oro (XAU)", "Ethereum", "Bitcoin", "NZD/USD", "AUD/USD", "EUR/USD", "S&P 500", "NASDAQ 100",
                          "GBP/USD")),
    "A1": dict(nom="📈 Oro 1H · ADX a favor de la tendencia (aprobada, pasado lejano plano)", tipo="adx", tf="1h",
               avisar=True, grupo="adx", mercados=("Oro (XAU)",), v=(20.0, 2.0, 3.0)),
    # 🐘 VÉLEZ · VELA ELEFANTE (estudio_velez + estudio_confirmaciones, pedido del usuario 12-dic-2026: "activa los
    # buenos"). Tendencia (EMA20 sobre EMA200 subiendo) · retroceso a la EMA20 en las últimas 6 velas · vela elefante a
    # favor (cuerpo ≥ 1,5× el medio, cierra en su 25 % extremo) · 8:00-10:30 Colombia · SL bajo la elefante · TP 2,5R.
    # Datos de 2026 (ene → ayer, costes al doble), CON confirmación fuerte (la vela siguiente cierra más allá del
    # extremo de la elefante): Oro +0,14R por operación (n=114, +15,7R) · Bitcoin +0,09R (n=105, +9,7R) · el 66-83 %
    # de las 144 hermanas gana. SIN confirmación casi plano (+0,03R) → se avisa, pero se entra con ✔️ CONFIRMADO.
    "V1": dict(nom="🐘 Vélez · vela elefante 15m (2026 con confirmación)", tipo="velez", tf="15m", avisar=True,
               grupo="velez", mercados=("Oro (XAU)", "Bitcoin"),
               v=("8:00-10:30", 1.5, True, True, "bajo la elefante", 2.5)),
}
# 📦 CRT RANGO 2 DÍAS (estudio_crt_rango, procedimiento del usuario 12-dic-2026: "rango → bias → entrada →
# confirmación en 15 o 5"). RANGO = la vela de 2 días (día de Nueva York, 17:00) · BIAS = en los 2 días siguientes el
# precio barre un extremo del rango CON la tendencia diaria a favor (cierre de ayer vs su EMA 20 diaria) · ENTRADA = una
# vela de 15m vuelve a cerrar DENTRO del rango · CONFIRMACIÓN = con paciencia, durante toda la vela de 2 días, una vela
# de 5m rompe la estructura (cierra sobre el último máximo antes del barrido; si sigue barriendo, el barrido se mueve) ·
# SL tras el barrido · TP 1:2. Datos de 2026 (ene → ayer, costes al doble): +0,25R por operación (n=97, +23,7R), gana en
# Oro, Bitcoin y Ethereum; 75 % de las hermanas de 2D ganan. Pedido del usuario: "Si" → avisa, lote mínimo.
# 💱 FOREX (pedido "también en forex"): la MISMA regla, fijada antes de mirar, en EUR/USD (único par con 15m y 5m largos
# validados): 2026 +0,10R por operación (n=41) y el 100 % de sus hermanas de 2D gana. Los demás pares: sin datos largos.
# 💱 Con los 7 pares completos (Dukascopy, 2026 ene → ayer) la misma regla en 'DÍA LTF MSS 2R': GBP/USD +0,34R/op (n=44),
# AUD/USD +0,26R (n=39), EUR/USD +0,12R (n=39); USD/JPY y USD/CHF pierden, USD/CAD en cero → pedido del usuario "Si":
# se agregan GBP/USD y AUD/USD.
CRT_RANGO_MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum", "EUR/USD", "GBP/USD", "AUD/USD")
REGLAS["C2"] = dict(nom="📦 CRT rango 2 días · barrido + tendencia + MSS 5m (2026)", tipo="crt_rango", tf="15m",
                    avisar=True, grupo="crt", mercados=CRT_RANGO_MERCADOS, v=("2D",))
# ✏️ Cambios del usuario (12-dic-2026): "el Stop loss por encima del último alto, para darle respeto al precio por si va
# ahí, me toma la liquidez y luego se da el movimiento" y "si la tendencia en 4 horas está bajista sólo búscame ventas,
# pero si la estructura llega a cambiar en 1 hora alcista me puede buscar compras, sólo si está en una buena zona de
# rechazo" → v = (rango, dirección, stop). Para volver a lo de antes: v=("2D",).
REGLAS["C2"]["v"] = ("2D", "estructura 4H + 1H en zona", "último alto 10")
# ✏️ Gestión (pedido 12-dic-2026: "las operaciones que sean en tendencia dejarlas correr, las que sean contra tendencia
# después de 10 pips asegurar stop loss en precio de entrada"):
#   · A FAVOR del 4H → sin TP fijo: al ir +1R el SL se sube detrás de cada bajo (alto) de 15m confirmado (3 velas a cada
#     lado); se cierra cuando lo toca, o a los 4 días.
#   · CONTRA el 4H → TP 1:2 y, al ir 10 pips a favor, el SL pasa al precio de entrada.
#   Ajuste del usuario: "el tema del SL léelo con riesgo-beneficio" → se asegura al ir CRT_BE_R veces el riesgo (1R).
CRT_GESTION = True
CRT_BE_R = 1.0
CRT_BE_PIPS = 10                                       # (ya no se usa: quedó en R)
CRT_MAX_VELAS_CORRER = 4 * 96
# ⏱️ CRT TIMING (pedido del usuario, 12-dic-2026: "colócalo en el bot, no hagas ninguna prueba"). Las MISMAS reglas
# del indicador de TradingView "CRT Timing · la jefa" (tradingview/crt_timing.pine), en velas de 5m:
#   · BIAS = RANGO CRT: la vela madre es el DÍA anterior (Nueva York, 17:00) → su máximo y su mínimo son el rango. Las
#     velas de 1H de adentro marcan la dirección: barre el bajo y cierra adentro → compras al alto · barre el alto y
#     cierra adentro → ventas al bajo · cierra fuera → rompe y sigue esa dirección · si llega al otro extremo, se acabó.
#   · TIMING (video StreetPips): en la apertura de cada vela de 1H, los primeros 15 min abren EN CONTRA del bias y
#     luego una vela de 5m cierra sobre el alto antes del mínimo (MSS) → entrada al cierre.
#   · SL detrás del mínimo (máximo) creado + 0,1 ATR · TP = el otro extremo del rango (o 1:3 si rompió) con R:R ≥ 2
#     (forex 3) · SL a la entrada al ir 1R a favor · se cierra a las 5:00 p. m. NY.
#   · Horario: cripto todo el día (menos 16 y 17 h NY) · oro y forex 1:00 a 12:00 NY (Londres + NY, como el video).
# SIN EXAMEN con precios reales (el usuario pidió no probar): el aviso lo dice y se mide en vivo. Apagar: avisar=False.
REGLAS["T1"] = dict(nom="⏱️ CRT Timing · rango diario + apertura 1H + MSS 5m (sin examen aún)", tipo="crt_timing",
                    tf="5m", avisar=True, grupo="crt_timing", mercados=CRT_RANGO_MERCADOS, v=("1D", "1h"))
PIP = {"EUR/USD": 0.0001, "GBP/USD": 0.0001, "AUD/USD": 0.0001, "NZD/USD": 0.0001, "USD/CAD": 0.0001,
       "USD/CHF": 0.0001, "USD/JPY": 0.01, "Oro (XAU)": 0.1, "Bitcoin": 1.0, "Ethereum": 0.1}
# ✅ Pedido del usuario (12-dic-2026, "activa los buenos"): F2 y E3 avisan, SOLO para entrar con su confirmación
# (estudio 2026: F2 con la vela siguiente fuerte en 1H +0,60R/op n=52 vs +0,18R sin ella · E3 esperando hasta 4 velas
# de 15m +0,18R/op n=118 vs −0,10R sin ella).
for _k in ("F2", "E3"):
    REGLAS[_k]["avisar"] = True
# ⏸️ Pedido del usuario (18-dic-2026, "Pausar y revalidar X1"): el cierre DIARIO de forex de Yahoo es una foto de las
# 00 UTC (≈ apertura) desde 2011, así que el IBS de X1 y su validación (estudio_forex/2) no son fiables. X1 sigue en
# papel EN SILENCIO mientras se revalida con HistData. Para volver a avisar: X1_AVISA = True.
# ❌ Revalidada con HistData (18-dic-2026): NO es válida. Su ventaja venía de mirar el futuro (el "cierre" de Yahoo es
# el del día anterior, así que el IBS medía la apertura). Con datos buenos: 17 pares nuevos 2020-hoy −0,15R (p=0,95).
X1_AVISA = False
REGLAS["X1"]["avisar"] = X1_AVISA
# 🧪 Pedido del usuario (17-dic-2026, "probar 9 mercados más"): Williams en los otros 9 mercados, EN SILENCIO (no manda
# nada). Con los datos que hay no se puede validar bien: 60 días reales de 30m dieron +0,28R/op (21 ops, USD/JPY 9 de 9)
# vs +0,80R los 9 actuales (24 ops). Se mide en vivo en papel y se anota en el registro (🧪 W30P); si gana, se activa.
# Para apagarlo: quitar "W30P" de REGLAS (o vaciar sus mercados). Para que avise: avisar=True y grupo="williams".
REGLAS["W30P"] = dict(REGLAS["W30"], nom="🧪 Williams 30m en prueba · 9 mercados nuevos (sin avisar)", avisar=False,
                      grupo="williams_prueba",
                      mercados=("Dow Jones (US30)", "DAX (GER40)", "Russell 2000", "FTSE 100 (UK100)", "Plata (XAG)",
                                "Petróleo WTI", "USD/JPY", "USD/CAD", "USD/CHF"))
# 🧪 Pedido del usuario (17-dic-2026, "Medir en papel"): W30H = William con el terreno "presente manda, pasado
# acompaña" (30m + ADX 30m ≥ 20 + 4H + diario a favor), en los 9 mercados de William, EN SILENCIO. Ver williams.py.
REGLAS["W30H"] = dict(REGLAS["W30"], nom="🧪 Williams 30m · presente + pasado (sin avisar)", avisar=False,
                      grupo="williams_prueba", terreno="presente")
# 🕯️ Pedido del usuario (11-dic-2026, "Integra todos los patrones de velas en escáner"): cada aviso de entrada lleva
# una línea con el patrón de velas japonesas de esa vela (los 15 del libro + 27 del Manual + DB Investing + indecisión),
# a favor o en contra. Solo información: NINGÚN patrón pasó el examen solo, así que no generan avisos propios.
VELAS_EN_AVISOS = True
# 🔔 Y además un AVISO PROPIO por cada patrón (pedido 11-dic-2026: "que den la alarma diciendo la naturaleza de ese
# patrón, si va para arriba y hasta dónde sube o dónde baja"). En velas de 1H ya cerradas, uno por mercado y vela,
# solo "como dice el libro" (giro tras un movimiento en contra / continuidad dentro del movimiento). Objetivos = la
# medida del patrón (su altura proyectada ×1 y ×2). Se apaga con False.
VELAS_AVISOS = True
VELAS_AVISOS_TF = "1h"            # (antes: una sola temporalidad; ahora manda VELAS_AVISOS_TFS)
VELAS_AVISOS_TFS = ("1h", "15m")  # temporalidades con aviso de patrón de velas (para quitar una, se saca de aquí)
VELAS_PRECIO_BROKER = True        # 💱 oro: patrones con el precio del bróker (XAUUSD al contado), no PAXG
CONFIRMA_REGLAS = {"F6": 1, "F4": ("5m", 4), "V1": 1, "F2": 1, "E3": 4}
CONFIRMA_OBLIGATORIA = {"V1", "F2", "E3"}   # sin confirmación NO ganan en 2026: el aviso dice "entra solo con ✔️"  # F4 (12-dic-2026, pedido "Si"): se confirma en velas de 5m, hasta 4
                                 # velas de 15m (12 de 5m). Estudio: F4 −0,10 / +0,37 / −0,01R → +0,02 / +0,21 / +0,42R.
                                 # ✔️ (11-dic-2026, pedido del usuario "Integra el f6") regla → velas de espera: mensaje
                                 # aparte si la vela siguiente cierra más allá del extremo de la vela de la señal.
                                 # Estudio (estudio_confirmaciones): F6 ciego sep-26→hoy +0,27R → +0,44R por operación
                                 # (n=98 → 54), acierto 39 % → 44 %. Solo información: la operación de papel no cambia.
VELAS_FIRME = True                # 🛡️ solo se avisa un patrón que AGUANTA las pequeñas diferencias de precio entre brókers
VELAS_FIRME_TOL = 0.1             # cuánto se mueven las velas en la prueba (fracción del ATR)
VELAS_RESUMEN = True              # 🌙 resumen de los patrones del día cada noche
VELAS_RESUMEN_HORA = 21          # hora Colombia del resumen
VELAS_VELA_COMPLETA = True        # el aviso sale solo con la vela completa (armada con sus velas menores cerradas)
_VELA_MENOR = {"1h": "15m", "15m": "5m"}
# Pedido del usuario (11-dic-2026): "que me muestre y me envíe mensaje cuando vaya acorde a la tendencia" → los avisos
# de patrones y de Delorrio solo salen A FAVOR de la tendencia.
VELAS_SOLO_A_FAVOR = True
# Si los datos llegan tarde (la vela cerró hace más de esto), el aviso del patrón NO se manda: llegaría viejo.
VELAS_MAX_ATRASO_MIN = {"1h": 20, "15m": 7}   # minutos máx. de atraso: más tarde ya no sirve y no se manda
DELORRIO_SOLO_A_FAVOR = True
FX_PARES = {"EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "AUD/USD": "AUDUSD=X", "USD/JPY": "JPY=X",
            "USD/CAD": "CAD=X", "USD/CHF": "CHF=X", "NZD/USD": "NZDUSD=X", "EUR/JPY": "EURJPY=X", "GBP/JPY": "GBPJPY=X",
            "EUR/CHF": "EURCHF=X", "EUR/AUD": "EURAUD=X", "GBP/CHF": "GBPCHF=X", "CAD/JPY": "CADJPY=X",
            "EUR/CAD": "EURCAD=X", "GBP/AUD": "GBPAUD=X", "NZD/JPY": "NZDJPY=X", "USD/MXN": "MXN=X", "USD/SGD": "SGD=X",
            "USD/NOK": "NOK=X", "USD/SEK": "SEK=X", "USD/ZAR": "ZAR=X"}


# ─────────── 🧭 lectura fractal (la misma del laboratorio y del panel de TradingView)
def rs(df, regla):
    kw = dict(origin="epoch") if regla.endswith(("h", "min")) else {}
    return df.resample(regla, label="left", closed="left", **kw).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def tipo_vela(df):
    """Igual que velaTF() del Pine: ±1 giro fuerte · ±2 envolvente · ±3 rechazo con mecha · ±4 giro débil · 9 doji · 0."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    o1, h1, l1, c1 = (np.r_[np.nan, x[:-1]] for x in (o, h, l, c))
    rg, cu = h - l, np.abs(c - o)
    with np.errstate(invalid="ignore", divide="ignore"):
        pos = np.where(rg > 0, (c - l) / rg, 0.5)
        ms, mi = h - np.maximum(o, c), np.minimum(o, c) - l
        conds = [rg <= 0,
                 (l < l1) & (c > l1) & (pos >= 0.6) & (cu >= 0.3 * rg),
                 (h > h1) & (c < h1) & (pos <= 0.4) & (cu >= 0.3 * rg),
                 (c > o) & (c1 < o1) & (o <= c1) & (c >= o1),
                 (c < o) & (c1 > o1) & (o >= c1) & (c <= o1),
                 (mi >= 2 * cu) & (mi >= 0.6 * rg), (ms >= 2 * cu) & (ms >= 0.6 * rg),
                 cu <= 0.1 * rg, (l < l1) & (c > l1), (h > h1) & (c < h1)]
    return np.select(conds, [0, 1, -1, 2, -2, 3, -3, 9, 4, -4], 0)


def vdir(t):
    return np.where((t == 0) | (t == 9), 0, np.sign(t))


def ema_dir(df):
    c = df.close
    e = c.ewm(span=50, adjust=False).mean()
    d = np.where((c > e) & (e >= e.shift(10)), 1, np.where((c < e) & (e <= e.shift(10)), -1, 0))
    d[:60] = 0
    return e.to_numpy(), d


def atr_w(df):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    return pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()


def indice_ultimas(df, k=4):
    """Índice del escáner solo en las k últimas velas cerradas del PLAN (en vivo no hace falta más)."""
    W = be.N_ESC + be.N_BASE + 45
    ix = np.full(len(df), np.nan)
    for j in range(max(W, len(df) - k), len(df)):
        try:
            x = be.medir_tv(df.iloc[j - W + 1:j + 1])
        except Exception:  # noqa: BLE001
            x = None
        if x:
            ix[j] = be.indice(x)
    return ix


def alinear(base_cierre, df_htf, delta, cols):
    R = pd.DataFrame({"t": df_htf.index + delta, **cols}).sort_values("t")
    return pd.merge_asof(pd.DataFrame({"t": base_cierre}), R, on="t", direction="backward")


def tabla(db, h1, esc, ultimas=3):
    """Las pantallas (clima, zona, plan, puerta) en las últimas velas de entrada, sin mirar el futuro.
    ultimas=None: TODA la historia (para el backtest; el índice del plan se mide en todas sus velas)."""
    E = ESCALERAS[esc]
    ultimas = ultimas or len(db)
    a_base = atr_w(db)[-ultimas:]
    db = db.iloc[-ultimas:]
    dp = h1 if esc == "A" else rs(h1, E["plan"])
    cierre = db.index + pd.Timedelta(E["base"])
    T = pd.DataFrame({"t": cierre})
    T["close"], T["high"], T["low"] = db.close.to_numpy(), db.high.to_numpy(), db.low.to_numpy()
    T["vela"] = tipo_vela(db)
    T["atr"] = a_base
    e, d = ema_dir(dp)
    P = alinear(cierre, dp, pd.Timedelta(E["plan"]), dict(ix=indice_ultimas(dp, 4 if ultimas <= 3 else len(dp)), e50=e, dT=d, atr=atr_w(dp),
                                                          c=dp.close.to_numpy()))
    T["p_ix"], T["p_e50"], T["p_dT"], T["p_atr"], T["p_c"] = P.ix, P.e50, P.dT, P.atr, P.c
    dz = rs(h1, E["zona"])
    Z = alinear(cierre, dz, pd.Timedelta(E["zona"]), dict(v=tipo_vela(dz), l20=dz.low.rolling(20).min().to_numpy(),
                                                          h20=dz.high.rolling(20).max().to_numpy(), atr=atr_w(dz)))
    T["z_v"], T["z_l20"], T["z_h20"], T["z_atr"] = Z.v, Z.l20, Z.h20, Z.atr
    for k, regla in enumerate(E["clima"]):
        dc = rs(h1, regla)
        _, dd = ema_dir(dc)
        C = alinear(cierre, dc, pd.Timedelta(regla), dict(d=dd, v=tipo_vela(dc)))
        T[f"c{k}_d"], T[f"c{k}_v"] = C.d, C.v
    T.index = db.index
    return T


def senales_fractal(T, v):
    """Todas las velas donde las pantallas se ALINEAN (y la anterior no): (posiciones, dir, sl, tp, tipo)."""
    clima_r, zona_r, puerta_r, plan_r, thr, tp_r, sl_r = v
    ix, c = T.p_ix.to_numpy(), T.close.to_numpy()
    dm = (T.p_c.to_numpy() - T.p_e50.to_numpy()) / np.where(T.p_atr > 0, T.p_atr, np.nan)
    d0, d1 = T.c0_d.to_numpy(), T.c1_d.to_numpy()
    clima = np.where(d0 == d1, d0, np.where((d0 != 0) & (d1 == 0), d0, np.where((d1 != 0) & (d0 == 0), d1, 0)))
    with np.errstate(invalid="ignore"):
        reb = ix <= -thr
        ten = (ix >= thr) & (T.p_dT.to_numpy() != 0)
    if plan_r == "rebote":
        ten = np.zeros_like(ten)
    elif plan_r == "tendencia":
        reb = np.zeros_like(reb)
    tipo = np.where(reb, 1, np.where(ten, -1, 0))
    d = np.where(reb, np.where(np.abs(dm) < 0.5, 0, -np.sign(dm)), np.where(ten, T.p_dT.to_numpy(), 0))
    if plan_r == "solo clima (sin escáner)":
        tipo, d = np.where(clima != 0, -1, 0), clima
    d = np.nan_to_num(d).astype(int)
    cok = np.where(d == 0, 0, np.where(clima == d, 1, np.where(clima == 0, 0, -1)))
    zv = vdir(T.z_v.to_numpy())
    zona = (d != 0) & ((zv == d) | (vdir(T.c0_v.to_numpy()) == d) | (vdir(T.c1_v.to_numpy()) == d)
                       | np.where(d > 0, c - T.z_l20.to_numpy() <= T.z_atr.to_numpy(),
                                  T.z_h20.to_numpy() - c <= T.z_atr.to_numpy()))
    tq = T.vela.to_numpy()
    if puerta_r == "fuerte o envolvente":
        puerta = (tq == d) | (tq == 2 * d)
    elif puerta_r == "cualquier vela a favor":
        puerta = vdir(tq) == d
    else:
        puerta = (tq == d) | (tq == 4 * d)
    puerta &= d != 0
    ok = puerta & ~((tipo == -1) & (cok == -1))
    ok &= (zona | (cok == 1)) if zona_r == "pine" else zona
    if clima_r == "a favor":
        ok &= cok == 1
    elif clima_r == "no contra":
        ok &= cok >= 0
    nuevo = ok & ~np.r_[False, ok[:-1]]
    a = T.atr.to_numpy()
    if sl_r == "pine":
        sl = np.where(d > 0, np.minimum(T.low.to_numpy() - 0.1 * a, c - 0.5 * a), np.maximum(T.high.to_numpy() + 0.1 * a, c + 0.5 * a))
    else:
        sl = c - d * a * (1.0 if sl_r == "1ATR" else 2.0)
    r = np.abs(c - sl)
    if tp_r == "plan":
        tp = np.where(tipo == 1, T.p_e50.to_numpy(), c + d * 2 * T.p_atr.to_numpy())
    else:
        tp = c + d * r * float(tp_r[0])
    with np.errstate(invalid="ignore"):
        nuevo &= ((tp - c) * d > 0) & (r > 0)
    return np.nonzero(nuevo)[0], d, sl, tp, tipo


def senal_fractal(T, v):
    """(dir, sl, tp) si la ÚLTIMA vela alinea las pantallas (y la anterior no), o None. Mismas reglas del laboratorio."""
    pos, d, sl, tp, _ = senales_fractal(T, v)
    k = len(T) - 1
    if len(T) < 2 or not len(pos) or pos[-1] != k:
        return None
    return int(d[k]), float(sl[k]), float(tp[k])


# ─────────── 🐋 escáner (las mismas reglas que el laboratorio del aviso)
def senal_escaner(df, v, est):
    """(dir, sl, tp) en la última vela cerrada con la regla v del escáner, o None. est = episodio de esta regla."""
    import estudio_aviso as ea
    x = be.medir_como_tv(df)
    if not x:
        return None
    F = pd.DataFrame([dict(conf=be.confianza(x), riesgo=be.riesgo(x), votos=be.votos(x), modo=be.modo(x),
                           **{k: x[k] for k in ("close", "atr", "media50", "dist_m", "dir_t", "max50", "min50", "max20",
                                                "min20", "techo", "piso", "giro_up", "giro_dn")})])
    conf_min, verde, vr, giro, tpm, slm, cual = v
    ld = ea.lado(F, conf_min, verde, vr)
    if cual == "rebote":
        ld = np.where(ld == 1, 1, 0)
    elif cual == "tendencia":
        ld = np.where(ld == -1, -1, 0)
    lado = int(ld[0])
    if lado == 0:                                          # episodio: un aviso por episodio, como el bot
        est["lado"], est["hecho"] = 0, False
        return None
    if lado != est.get("lado"):
        est["lado"], est["hecho"] = lado, False
    if est.get("hecho"):
        return None
    d, sl, tp = ea.plan(F, ld, tpm, slm)
    dd = int(d[0])
    if dd == 0:
        return None
    if giro == "giro":
        ok = bool(x["giro_up"] if dd > 0 else x["giro_dn"])
    elif giro == "sin giro":
        ok = True
    else:                                                  # patrón de la biblioteca en la última vela
        import biblioteca_patrones as bib
        w = df.iloc[-60:].assign(volume=1.0)
        P = bib.patrones(w if dd > 0 else bib.espejo(w))
        ok = bool(P[giro[len("patrón: "):]][0][-1])
    if not ok:
        return None
    est["hecho"] = True
    return dd, float(sl[0]), float(tp[0])


# ─────────── 🥇 RSI2 a favor de la tendencia (las mismas reglas que estudio_15m.f_rsi2 + estudio_todo_tendencia)
def _tend_htf(cierres, regla, span, atras, t):
    """+1/−1/0: la vela ANTERIOR (ya cerrada) de la temporalidad 'regla' sobre/bajo su EMA y la EMA a favor."""
    X = cierres.resample(regla).last().dropna()
    e = X.ewm(span=span, adjust=False).mean()
    v = pd.Series(np.where((X > e) & (e > e.shift(atras)), 1, np.where((X < e) & (e < e.shift(atras)), -1, 0)),
                  index=X.index)
    v = v[v.index < pd.Timestamp(t).floor(regla)]          # la última vela de esa temporalidad YA cerrada
    return int(v.iloc[-1]) if len(v) else 0


GATILLO = {"rsi2": "RSI(2) bajo 5", "wr": "Williams %R(10) bajo −90", "bb": "cierre fuera de la Bollinger(20,2)"}


def senal_cansancio(df, h1, v):
    """(dir, sl, tp) en la última vela cerrada de 15m, o None. Las mismas reglas que estudio_retroceso."""
    tipo, p, slm, tpr = v
    if len(df) < 260:
        return None
    c = df.close.astype(float)
    e200 = c.ewm(span=200, adjust=False).mean()
    pend = e200 - e200.shift(48)
    t15 = 1 if (c.iloc[-1] > e200.iloc[-1] and pend.iloc[-1] > 0) else (-1 if (c.iloc[-1] < e200.iloc[-1] and pend.iloc[-1] < 0) else 0)
    if t15 == 0:
        return None
    if tipo == "rsi2":
        delta = np.diff(c.to_numpy(), prepend=c.iloc[0])
        up = pd.Series(np.maximum(delta, 0)).ewm(alpha=1 / 2, adjust=False).mean()
        dn = pd.Series(np.maximum(-delta, 0)).ewm(alpha=1 / 2, adjust=False).mean()
        x = float((100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).iloc[-1])
        cans = 1 if x < p else (-1 if x > 100 - p else 0)
    elif tipo == "wr":
        h10, l10 = df.high.astype(float).rolling(10).max().iloc[-1], df.low.astype(float).rolling(10).min().iloc[-1]
        x = -100 * (h10 - c.iloc[-1]) / (h10 - l10) if h10 > l10 else -50.0
        cans = 1 if x < -100 + p else (-1 if x > -p else 0)
    else:
        m20, s20 = c.rolling(20).mean().iloc[-1], c.rolling(20).std().iloc[-1]
        cans = 1 if c.iloc[-1] < m20 - 2 * s20 else (-1 if c.iloc[-1] > m20 + 2 * s20 else 0)
    if cans != t15:
        return None
    t = df.index[-1]
    ch = h1.close.astype(float)
    if _tend_htf(ch, "1D", 50, 5, t) != t15 or _tend_htf(ch, "4h", 50, 6, t) != t15:
        return None
    a = float(atr_w(df)[-1])
    e = float(c.iloc[-1])
    return t15, e - t15 * slm * a, e + t15 * slm * tpr * a


def senal_adx(df, h1, v):
    """(dir, sl, tp) o None. df = velas de 1H cerradas. Las mismas reglas que estudio_cursos C2 con la hermana
    [a favor de la tendencia triple · con confirmación · SL 2 ATR · TP 3R]: el ADX da la señal en la PENÚLTIMA vela y
    la ÚLTIMA (la confirmación) cierra a favor → se entra a su cierre."""
    nivel, slm, tpr = v
    if len(df) < 300:
        return None
    o, h, l, c = (df[k].astype(float) for k in ("open", "high", "low", "close"))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    ndm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    at = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / at
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / at
    adx = (100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)).ewm(alpha=1 / 14, adjust=False).mean()
    fuerte = (adx > nivel) & (adx > adx.shift(1))
    cu, cd = (pdi > ndi) & fuerte, (ndi > pdi) & fuerte
    i = -2
    d = 1 if (cu.iloc[i] and not cu.iloc[i - 1]) else (-1 if (cd.iloc[i] and not cd.iloc[i - 1]) else 0)
    if d == 0:
        return None
    e200 = c.ewm(span=200, adjust=False).mean()
    pend = e200.iloc[i] - e200.iloc[i - 48]
    t1 = 1 if (c.iloc[i] > e200.iloc[i] and pend > 0) else (-1 if (c.iloc[i] < e200.iloc[i] and pend < 0) else 0)
    ti = df.index[i]
    ch = h1.close.astype(float)
    if t1 != d or _tend_htf(ch, "1D", 50, 5, ti) != d or _tend_htf(ch, "4h", 50, 6, ti) != d:
        return None
    if (c.iloc[-1] - o.iloc[-1]) * d <= 0:              # vela de confirmación a favor
        return None
    a = float(atr_w(df)[-1])
    e = float(c.iloc[-1])
    return d, e - d * slm * a, e + d * slm * tpr * a


def senal_velez(df, v):
    """(dir, sl, tp) o None en la última vela cerrada de 15m. Las mismas reglas que estudio_velez.senales."""
    ventana, mult, retroceso, pendiente, stop, tpr = v
    if len(df) < 260:
        return None
    o, h, l, c = (df[k].astype(float).to_numpy() for k in ("open", "high", "low", "close"))
    cs = df.close.astype(float)
    e20 = cs.ewm(span=20, adjust=False).mean().to_numpy()
    e200s = cs.ewm(span=200, adjust=False).mean()
    e200, pend = e200s.to_numpy(), (e200s - e200s.shift(16)).to_numpy()
    cm = (df.close.astype(float) - df.open.astype(float)).abs().rolling(20).mean().shift(1).to_numpy()
    tco = df.index[-1].tz_convert("America/Bogota")
    hm = tco.hour * 60 + tco.minute
    ok_v = {"8:00-10:30": 8 * 60 <= hm < 10 * 60 + 30, "Londres+NY": 2 * 60 <= hm < 10 * 60 + 30}.get(ventana, True)
    i = len(c) - 1
    if not ok_v or not cm[i] > 0:
        return None
    cu, rg = c[i] - o[i], h[i] - l[i]
    if rg <= 0 or abs(cu) < mult * cm[i]:
        return None
    d = 1 if cu > 0 else -1
    if d > 0 and not (c[i] > e200[i] and e20[i] > e200[i] and c[i] > e20[i] and (c[i] - l[i]) >= 0.75 * rg):
        return None
    if d < 0 and not (c[i] < e200[i] and e20[i] < e200[i] and c[i] < e20[i] and (h[i] - c[i]) >= 0.75 * rg):
        return None
    if pendiente and not (pend[i] * d > 0):
        return None
    if retroceso:
        k = slice(i - 6, i)
        if not ((l[k] <= e20[k]).any() if d > 0 else (h[k] >= e20[k]).any()):
            return None
    a = float(atr_w(df)[-1])
    sl = (l[i] - 0.1 * a) if d > 0 else (h[i] + 0.1 * a)
    if stop == "2 ATR":
        sl = c[i] - d * 2 * a
    return d, sl, c[i] + d * tpr * abs(c[i] - sl)


def _bloques_ny(idx, rango):
    x = idx.tz_convert("America/New_York").tz_localize(None) - pd.Timedelta(hours=17)
    dias = ((x - pd.Timestamp("2000-01-01")) // pd.Timedelta(days=1)).to_numpy()
    hrs = x.hour.to_numpy()
    return {"4H": dias * 6 + hrs // 4, "12H": dias * 2 + hrs // 12, "1D": dias, "2D": dias // 2}[rango], dias


def estructura_htf(df, regla, n=3):
    """(estado, último bajo, último alto) de la estructura en 4H / 1H con velas YA cerradas al cierre de la última vela
    de df. Estado 1 alcista / −1 bajista: cambia cuando una vela CIERRA más allá del último alto (bajo) confirmado
    (n velas a cada lado). Igual que estudio_crt_v2._estructura."""
    fin_df = df.index[-1] + (df.index[-1] - df.index[-2])
    o = df.resample(regla, label="left", closed="left").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    o = o[o.index + pd.Timedelta(regla) <= fin_df]
    h, l, c = o.high.to_numpy(float), o.low.to_numpy(float), o.close.to_numpy(float)
    e, uH, uL, zl, zh = 0, np.nan, np.nan, np.nan, np.nan
    for i in range(len(o)):
        k = i - n
        if k >= n:
            if h[k] == h[k - n:i + 1].max():
                uH, zh = h[k], h[k]
            if l[k] == l[k - n:i + 1].min():
                uL, zl = l[k], l[k]
        if uH == uH and c[i] > uH:
            e, uH = 1, np.nan
        if uL == uL and c[i] < uL:
            e, uL = -1, np.nan
    return e, zl, zh


def stop_respeto(h, l, j, d, ext, alto, n=10):
    """El nivel del SL con RESPETO: el último alto (venta) / bajo (compra) de 15m confirmado (n velas a cada lado) que
    quedó más allá del barrido; si está a más de medio rango, la mecha del barrido."""
    for k in range(j - n, n - 1, -1):
        ventana = slice(k - n, k + n + 1)
        if d < 0 and h[k] == h[ventana].max() and h[k] > ext:
            return float(h[k]) if h[k] - ext <= 0.5 * alto else float(ext)
        if d > 0 and l[k] == l[ventana].min() and l[k] < ext:
            return float(l[k]) if ext - l[k] <= 0.5 * alto else float(ext)
        if j - k > 2000:
            break
    return float(ext)


def senal_crt_rango(df, v):
    """📦 (dir, sl, tp, extra) o None en la última vela de 15m cerrada. Las mismas reglas que estudio_crt_rango.senales
    con ('2D', 'barrido + tendencia', 'regreso al rango', 'opuesto (DOL)', 'tras el barrido'). extra = rango y fin."""
    rango = v[0]
    if len(df) < 400:
        return None
    h, l, c = (df[k].astype(float).to_numpy() for k in ("high", "low", "close"))
    b, dias = _bloques_ny(df.index, rango)
    q_ini = np.nonzero(np.r_[True, b[1:] != b[:-1]])[0]
    if len(q_ini) < 2:
        return None
    s_, p_ = q_ini[-1], q_ini[-2]
    if p_ == 0:                                           # el rango anterior debe estar completo
        return None
    H, L = h[p_:s_].max(), l[p_:s_].min()
    cd_ = pd.Series(c).groupby(dias).last()
    td = np.sign(cd_ - cd_.ewm(span=20, adjust=False).mean()).shift(1)
    tend = td.reindex(dias).fillna(0).to_numpy()
    a = atr_w(df)
    n = len(c)
    d, ext, j = 0, None, None
    for k in range(s_, n):
        if d == 0:
            if l[k] < L and h[k] <= H:
                d, ext = 1, l[k]
            elif h[k] > H and l[k] >= L:
                d, ext = -1, h[k]
            continue
        ext = min(ext, l[k]) if d > 0 else max(ext, h[k])
        if (h[k] > H) if d > 0 else (l[k] < L):
            return None
        if (c[k] > L) if d > 0 else (c[k] < H):
            j = k
            break
    if j is None or j != n - 1:
        return None
    sentido = v[1] if len(v) > 1 else "tendencia diaria"
    info_dir = ""
    afavor = True
    if sentido == "tendencia diaria":
        if tend[j] != d:
            return None
        info_dir = "con la tendencia diaria a favor"
    else:
        e4, z4l, z4h = estructura_htf(df, "4h")
        if e4 == d:
            info_dir = f"con la estructura de 4H {'alcista' if d > 0 else 'bajista'}"
        else:
            e1 = estructura_htf(df, "1h")[0]
            z = z4l if d > 0 else z4h
            if not (sentido == "estructura 4H + 1H en zona" and e1 == d and z == z and ((ext <= z) if d > 0 else (ext >= z))):
                return None
            afavor = False
            info_dir = (f"contra el 4H, pero la estructura de 1H ya cambió a {'alcista' if d > 0 else 'bajista'} y el "
                        f"barrido llegó a la zona de rechazo del último {'bajo' if d > 0 else 'alto'} de 4H ({_px(z)})")
    obj = H if d > 0 else L
    respeto = len(v) > 2 and v[2].startswith("último alto")
    base = stop_respeto(h, l, j, d, ext, H - L) if respeto else float(ext)
    sl = base - d * 0.1 * a[j]
    if (obj - c[j]) * d <= 0 or (c[j] - sl) * d <= 0:
        return None
    larg = {"4H": pd.Timedelta(hours=4), "12H": pd.Timedelta(hours=12), "1D": pd.Timedelta(days=1),
            "2D": pd.Timedelta(days=2)}[rango]
    ini_ny = pd.Timestamp("2000-01-01") + int(b[s_]) * larg + pd.Timedelta(hours=17)
    fin_bloque = ini_ny.tz_localize("America/New_York", ambiguous=False, nonexistent="shift_forward").tz_convert("UTC") + larg
    return d, float(sl), float(obj), dict(H=float(H), L=float(L), ext=float(ext), fin=str(fin_bloque),
                                          off=float(0.1 * a[j]), slb=float(base), dir=info_dir,
                                          afavor=bool(afavor))


def senal_crt_timing(df, v, mercado=""):
    """⏱️ (dir, sl, tp, extra) o None en la última vela de 5m cerrada. Igual que tradingview/crt_timing.pine con
    'Rango CRT (vela madre)', vela de timing H1, 'Abre en contra (15 min)', MSS, ajustes automáticos y sin EMA."""
    if len(df) < 400:
        return None
    o, h, l, c = (df[k].astype(float).to_numpy() for k in ("open", "high", "low", "close"))
    n = len(c)
    ny = df.index.tz_convert("America/New_York")
    dia = ((ny.tz_localize(None) - pd.Timedelta(hours=17)).floor("D")).to_numpy()
    hora = ny.hour.to_numpy()
    minuto = ny.minute.to_numpy()
    hr = df.index.floor("1h").to_numpy()
    a = atr_w(df)
    cripto = mercado in ("Bitcoin", "Ethereum")
    forex = "/" in mercado
    rr_min = 3.0 if forex else 2.0
    # días de Nueva York: máximo / mínimo de cada uno
    ini_d = np.nonzero(np.r_[True, dia[1:] != dia[:-1]])[0]
    if len(ini_d) < 3:
        return None
    hoy0 = ini_d[-1]
    p0 = ini_d[-2]
    if p0 == 0:                                           # el día anterior debe estar completo
        return None
    mH, mL = h[p0:hoy0].max(), l[p0:hoy0].min()
    k5 = ini_d[-6] if len(ini_d) >= 7 else ini_d[1]
    d5H, d5L = h[k5:hoy0].max(), l[k5:hoy0].min()
    # BIAS del rango, vela a vela desde que empezó el día (igual que el Pine)
    bias = np.zeros(n - hoy0, int)
    tgt = np.full(n - hoy0, np.nan)
    rd, rt = 0, np.nan
    for k in range(hoy0, n):
        if k > hoy0 and hr[k] != hr[k - 1]:               # cerró una vela de 1H de adentro
            q = np.nonzero(hr[hoy0:k] == hr[k - 1])[0] + hoy0
            iH, iL, iC = h[q].max(), l[q].min(), c[q[-1]]
            if iL < mL and iC > mL and iH <= mH:
                rd, rt = 1, mH
            elif iH > mH and iC < mH and iL >= mL:
                rd, rt = -1, mL
            elif iC > mH:
                rd, rt = 1, np.nan
            elif iC < mL:
                rd, rt = -1, np.nan
        if rd != 0 and rt == rt and ((h[k] >= rt) if rd > 0 else (l[k] <= rt)):
            rd = 0
        bias[k - hoy0] = rd
        tgt[k - hoy0] = rt if rd != 0 else np.nan
    # la apertura de 1H vigilada: la última de hoy, si la vela de 1H sigue en curso
    t0 = n - 1
    while t0 > hoy0 and not (minuto[t0] == 0):
        t0 -= 1
    if minuto[t0] != 0 or hr[t0] != hr[n - 1]:
        return None
    hh = hora[t0]
    if not ((hh not in (16, 17)) if cripto else (1 <= hh <= 12)):
        return None
    d = int(bias[t0 - hoy0])
    if d == 0:
        return None
    T = tgt[t0 - hoy0]
    if T != T:                                            # rompió el rango: el extremo de 5 días si está por delante
        T = (d5H if d5H > c[t0] else np.nan) if d > 0 else (d5L if d5L < c[t0] else np.nan)
    wO = o[t0]
    ext, hmx, ref, ok15 = None, None, None, False
    for k in range(t0, n):
        if T == T and ((h[k] >= T) if d > 0 else (l[k] <= T)):
            return None
        if not ok15 and k - t0 >= 2:                      # los primeros 15 minutos: EN CONTRA del bias
            if (c[k] < wO) if d > 0 else (c[k] > wO):
                ok15 = True
            else:
                return None
        hmx = (h[k] if d > 0 else l[k]) if hmx is None else (max(hmx, h[k]) if d > 0 else min(hmx, l[k]))
        if ext is None or ((l[k] < ext) if d > 0 else (h[k] > ext)):
            ext, ref = (l[k] if d > 0 else h[k]), hmx
        elif ok15 and ((c[k] > ref) if d > 0 else (c[k] < ref)):
            if k != n - 1:
                return None                               # ya confirmó antes: la ventana terminó
            sl = ext - d * 0.1 * a[k]
            r = abs(c[k] - sl)
            if not r > 0:
                return None
            if T == T and (T - c[k]) * d < rr_min * r:
                return None                               # no da el R:R mínimo hasta el objetivo
            tp = T if T == T else c[k] + d * 3 * r
            cierre = (pd.Timestamp(dia[k]) + pd.Timedelta(days=1, hours=17)).tz_localize(
                "America/New_York", ambiguous=False, nonexistent="shift_forward").tz_convert("UTC")
            return d, float(sl), float(tp), dict(H=float(mH), L=float(mL), ext=float(ext), ref=float(ref),
                                                 apertura=float(wO), hora=int(hh), timing=True, afavor=False,
                                                 rompio=bool(tgt[t0 - hoy0] != tgt[t0 - hoy0]), rr_min=rr_min,
                                                 cierre=str(cierre))
    return None


def confirmacion_mss_dia(op, dm, ahora=None):
    """✔️ MSS en 5m con PACIENCIA (estudio_confirmaciones.confirmar_dia 'DÍA LTF MSS 2R'): desde el cierre de la vela
    de la señal hasta el fin de la vela del rango, se espera que una vela de 5m cierre más allá del último máximo
    (compras) / mínimo (ventas) de las 36 velas de 5m previas al barrido. Si sigue barriendo, el barrido se mueve.
    → ('confirmado', mensaje, (t, e, sl, tp)) · ('no', '', None) · ('esperando', '', None) · ('tarde', '', None)."""
    if dm is None or dm.empty:
        return "esperando", "", None
    d = op["d"]
    t_sig = pd.Timestamp(op["t"])
    paso_s = pd.Timedelta(op["tf"])
    h, l, c = (dm[k].astype(float).to_numpy() for k in ("high", "low", "close"))
    tt = dm.index
    k0 = int(tt.searchsorted(t_sig + paso_s))            # (no asi8: la unidad puede ser us o ns)
    q = max(1, int(paso_s / pd.Timedelta("5min")))
    if k0 < 36:
        return "no", "", None
    w0 = max(0, k0 - q)
    jx = w0 + (int(np.argmin(l[w0:k0])) if d > 0 else int(np.argmax(h[w0:k0])))
    ext = op["vl"] if d > 0 else op["vh"]

    def ref_(jx):
        a0 = max(0, jx - 36)
        return (h[a0:jx].max() if d > 0 else l[a0:jx].min()) if jx > a0 else (h[jx] if d > 0 else l[jx])
    ref = ref_(jx)
    fin = pd.Timestamp(op["crt"]["fin"])
    for k in range(k0, len(c)):
        if tt[k] >= fin:
            return "no", "", None
        if (l[k] < ext) if d > 0 else (h[k] > ext):
            ext, jx = (l[k] if d > 0 else h[k]), k
            ref = ref_(jx)
            if (op["crt"]["H" if d > 0 else "L"] - ext) * d <= 0:
                return "no", "", None
            continue
        if (c[k] > ref) if d > 0 else (c[k] < ref):
            ahora_ = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
            ahora_ = ahora_.tz_localize("UTC") if ahora_.tzinfo is None else ahora_
            if ahora_ - (tt[k] + pd.Timedelta("5min")) > pd.Timedelta(minutes=7):
                return "tarde", "", None
            e = float(c[k])
            slb = op["crt"].get("slb", ext)                # SL con respeto: el último alto/bajo, o el barrido si lo pasó
            base = min(slb, ext) if d > 0 else max(slb, ext)
            sl = float(base - d * op["crt"]["off"])
            if (e - sl) * d <= 0:
                return "no", "", None
            tp = e + d * 2.0 * abs(e - sl)
            gest = gestion_crt(op)
            if gest == "correr":                           # a favor: sin TP fijo; el DOL queda como referencia
                dol = op["crt"]["H" if d > 0 else "L"]
                tp = dol if (dol - e) * d > 2.0 * abs(e - sl) else tp
            pct = lambda x: f"{(x / e - 1) * 100:+.2f}%"
            col = lambda x: x.tz_convert("America/Bogota").strftime("%H:%M")
            van = lambda x: (x.tz_convert("America/New_York") + pd.Timedelta(hours=7)).strftime("%H:%M")
            msg = (f"✔️ 📦 CRT CONFIRMADO · {op['m']} · ruptura de estructura en 5m\n"
                   f"{'🟢 COMPRA' if d > 0 else '🔴 VENTA'} · la vela de 5m de {col(tt[k])} Colombia ({van(tt[k])} en "
                   f"Vantage) cerró en {_px(e)}, {'por encima del último máximo' if d > 0 else 'por debajo del último mínimo'}"
                   f" antes del barrido ({_px(ref)})\n"
                   f"📍 Entrada: {_px(e)}\n"
                   f"🛑 SL {_px(sl)} ({pct(sl)}) · "
                   f"{'detrás del barrido (' + _px(ext) + ')' if base == ext else 'con respeto, ' + ('debajo del último bajo' if d > 0 else 'encima del último alto') + ' (' + _px(base) + ') más allá del barrido (' + _px(ext) + ')'}\n"
                   + (f"🏃 A FAVOR de la tendencia de 4H → DÉJALA CORRER: sin TP fijo. Cuando vaya +1R "
                      f"({_px(e + d * abs(e - sl))}) te aviso para subir el SL detrás de cada "
                      f"{'bajo' if d > 0 else 'alto'} de 15m. Referencia: {_px(tp)} ({pct(tp)})\n" if gest == "correr" else
                      f"✅ TP {_px(tp)} ({pct(tp)}) · R:R 1:2\n"
                      + (f"🔒 CONTRA la tendencia de 4H: cuando vaya {CRT_BE_R:g}R a favor "
                         f"({_px(e + d * CRT_BE_R * abs(e - sl))}) mueve el SL a la entrada ({_px(e)})\n"
                         if gest == "be" else "")) +
                   f"🎯 DOL del rango: {_px(op['crt']['H' if d > 0 else 'L'])}\n"
                   f"📊 Estudio 2026: +0,25R por operación (97 operaciones), ganó en Oro, Bitcoin y Ethereum.\n"
                   f"⚠️ Lote mínimo (1% o menos).")
            return "confirmado", msg, (str(tt[k]), e, sl, float(tp))
    return "esperando", "", None


def tend_triple(df, h1):
    """+1/−1/0: tendencia "triple" en la última vela de df (precio vs EMA200 y su pendiente de 48 velas) + la vela
    ANTERIOR del 4H y del diario vs su EMA50. La misma que el Ballena Escáner (oTri)."""
    c = df.close.astype(float)
    e = c.ewm(span=200, adjust=False).mean()
    t = 1 if (c.iloc[-1] > e.iloc[-1] and e.iloc[-1] > e.iloc[-49]) else (-1 if (c.iloc[-1] < e.iloc[-1] and e.iloc[-1] < e.iloc[-49]) else 0)
    if t == 0:
        return 0
    ch, ti = h1.close.astype(float), df.index[-1]
    return t if _tend_htf(ch, "1D", 50, 5, ti) == t and _tend_htf(ch, "4h", 50, 6, ti) == t else 0


def senal_rsi2(df, h1, v):
    """Compatibilidad: O1 original (umbral, slm, tpr)."""
    return senal_cansancio(df, h1, ("rsi2",) + tuple(v))


def senal_ibs_diario(D, v):
    """(dir, sl, tp) en la última vela DIARIA cerrada de D, o None. Las mismas reglas que estudio_forex2 (REGLA)."""
    u, slm, tpr = v
    if D is None or len(D) < 260:
        return None
    c = D.close.astype(float)
    e200 = c.ewm(span=200, adjust=False).mean()
    pend = e200 - e200.shift(48)
    t200 = 1 if (c.iloc[-1] > e200.iloc[-1] and pend.iloc[-1] > 0) else (-1 if (c.iloc[-1] < e200.iloc[-1] and pend.iloc[-1] < 0) else 0)
    if t200 == 0:
        return None
    e50 = c.ewm(span=50, adjust=False).mean()
    regla = lambda k: 1 if (c.iloc[-2] > e50.iloc[-2] and e50.iloc[-2] > e50.iloc[-2 - k]) else (
        -1 if (c.iloc[-2] < e50.iloc[-2] and e50.iloc[-2] < e50.iloc[-2 - k]) else 0)
    if regla(5) != t200 or regla(6) != t200:
        return None
    h, l = float(D.high.iloc[-1]), float(D.low.iloc[-1])
    ibs = (float(c.iloc[-1]) - l) / max(h - l, 1e-12)
    cans = 1 if ibs < u else (-1 if ibs > 1 - u else 0)
    if cans != t200:
        return None
    a = float(atr_w(D)[-1])
    e = float(c.iloc[-1])
    return t200, e - t200 * slm * a, e + t200 * slm * tpr * a


# ─────────── 📲 avisos reales (solo reglas con avisar=True: hoy F6)
def _px(x):
    return f"{x:,.2f}" if abs(x) >= 1 else f"{x:.5f}"


def _vela(df, d):
    """🕯️ Patrón de velas japonesas de la vela de entrada (todos los de los PDF), como información. '' si no hay."""
    if not VELAS_EN_AVISOS:
        return ""
    try:
        import velas_japonesas as vj
        return vj.linea(df, d)
    except Exception:  # noqa: BLE001
        return ""


CONFIRMA_TXT = {
    "F6": "con esta confirmación F6 ganó +0,44R por operación en el examen ciego (sin ella +0,27R), acierto 44 % en vez de 39 %",
    "F4": "con esta confirmación en 5m F4 ganó en los 3 periodos (+0,02 / +0,21 / +0,42R por operación); sin ella "
          "−0,10 / +0,37 / −0,01R",
    "V1": "en 2026 con esta confirmación Vélez ganó +0,14R por operación en Oro y +0,09R en Bitcoin; sin ella casi plano",
    "F2": "en 2026 con esta confirmación F2 ganó +0,60R por operación (52 operaciones); sin ella +0,18R",
    "E3": "en 2026 con esta confirmación E3 ganó +0,18R por operación (118 operaciones); sin ella perdía −0,10R",
}


def confirmacion_op(op, df, espera=1, ahora=None, dm=None):
    """espera: un número (velas de la MISMA temporalidad) o (temporalidad menor, velas de la señal): ahí se mira en las
    velas menores `dm` (ej. F4: 5m, hasta 4 velas de 15m = 12 de 5m)."""
    if isinstance(espera, tuple):
        tf_m, n = espera
        if dm is None or dm.empty:
            return "esperando", ""
        paso_s = pd.Timedelta(op["tf"])
        q = max(1, int(paso_s / pd.Timedelta(tf_m)))
        return _confirmacion_op(op, dm[dm.index >= pd.Timestamp(op["t"]) + paso_s].iloc[:n * q], n * q,
                                pd.Timedelta(tf_m), ahora)
    t0 = pd.Timestamp(op["t"])
    return _confirmacion_op(op, df[df.index > t0].iloc[:espera], espera, pd.Timedelta(op["tf"]), ahora)


def _confirmacion_op(op, sig, espera, paso, ahora=None):
    """✔️ ¿Alguna de las `espera` velas siguientes a la señal cerró más allá del extremo de la vela de la señal (máximo
    en compras, mínimo en ventas) sin tocar antes el stop? → ('confirmado', mensaje) · ('no', '') · ('esperando', '')
    · ('tarde', '') si ya pasó el momento · ('ya llegó', '') si ya tocó el objetivo."""
    d, sl, tp = op["d"], op["sl"], op["tp"]
    ext = op["vh"] if d > 0 else op["vl"]
    for t, v in sig.iterrows():
        if (v.low <= sl) if d > 0 else (v.high >= sl):
            return "no", ""
        if (v.high >= tp) if d > 0 else (v.low <= tp):
            return "ya llegó", ""
        if (v.close > ext) if d > 0 else (v.close < ext):
            ahora = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
            ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora
            if ahora - (t + paso) > pd.Timedelta(minutes=20 if paso >= pd.Timedelta("1h") else 7):
                return "tarde", ""
            e = float(v.close)
            r = abs(e - sl)
            rr = abs(tp - e) / r if r else 0
            pct = lambda x: f"{(x / e - 1) * 100:+.2f}%"
            col = lambda x: x.tz_convert("America/Bogota").strftime("%H:%M")
            van = lambda x: (x.tz_convert("America/New_York") + pd.Timedelta(hours=7)).strftime("%H:%M")
            return "confirmado", (
                f"✔️ {op['regla']} CONFIRMADO · {op['m']} · {op['tf']} (confirmación en velas de "
                f"{int(paso.total_seconds() // 60)}m)\n"
                f"{'🟢 COMPRA' if d > 0 else '🔴 VENTA'} · la vela de {col(t)} a {col(t + paso)} Colombia ({van(t)} en "
                f"Vantage) cerró en {_px(e)}, {'por encima del máximo' if d > 0 else 'por debajo del mínimo'} de la vela de "
                f"la señal ({_px(ext)})\n"
                f"📍 Entrada con confirmación: {_px(e)}\n"
                f"🛑 SL {_px(sl)} ({pct(sl)}) · el mismo\n"
                f"✅ TP {_px(tp)} ({pct(tp)}) · el mismo · R:R 1:{rr:.1f}\n"
                f"📊 Estudio: {CONFIRMA_TXT.get(op['regla'], '')}.\n"
                f"⚠️ Lote mínimo (1% o menos).")
    if len(sig) >= espera:
        return "no", ""
    return "esperando", ""


def _espera_conf(op):
    if op.get("regla") not in CONFIRMA_REGLAS:
        return ""
    esp = CONFIRMA_REGLAS[op["regla"]]
    lado = 'por encima del máximo' if op['d'] > 0 else 'por debajo del mínimo'
    if op["regla"] in CONFIRMA_OBLIGATORIA:
        n_ = esp[1] if isinstance(esp, tuple) else esp
        return (f"⏳ NO entres todavía: entra SOLO si llega el mensaje ✔️ CONFIRMADO (una vela de {op.get('tf', '15m')} "
                f"cierra {lado} de esta vela{'' if n_ == 1 else f', se espera hasta {n_} velas'}). Sin confirmación "
                f"esta regla no gana.\n")
    if isinstance(esp, tuple):
        return (f"⏳ Si prefieres más seguridad, espera el mensaje ✔️ CONFIRMADO: llega si una vela de {esp[0]} cierra "
                f"{lado} de esta vela (se espera hasta {esp[1]} velas de {op.get('tf', '15m')}).\n")
    return ("⏳ Si prefieres más seguridad, espera el mensaje ✔️ CONFIRMADO: llega si la próxima vela cierra "
            f"{lado} de esta vela.\n")


def _calidad_w(op):
    """🅰️🅱️©️ línea de calidad de una entrada de Williams (o None)."""
    import williams as wl
    return wl.calidad(op.get("wr"))


def _riesgo_w(op):
    """💵/⛔ lo que está en juego con 0,01 lote frente al tope de la dueña (o None)."""
    import williams as wl
    return wl.linea_riesgo(op.get("m"), op.get("e"), op.get("sl"))


def mensaje_entrada(R, op):
    txt = _mensaje_entrada(R, op)
    if R.get("grupo") == "williams":
        return txt                                     # corto: sin el texto de la vela
    return txt + (f"\n{op['vela']}" if op.get("vela") else "")


def _mensaje_entrada(R, op):
    lado = "🟢 COMPRA" if op["d"] > 0 else "🔴 VENTA"
    pct = lambda x: f"{(x / op['e'] - 1) * 100:+.2f}%"
    rr = abs(op["tp"] - op["e"]) / abs(op["e"] - op["sl"]) if op["e"] != op["sl"] else 0
    if R.get("grupo") == "forex":
        return (f"💱 FOREX · {op['m']} · VELA DIARIA · REGLA VALIDADA (17 pares nuevos, 2020-hoy)\n"
                f"📈 Tendencia diaria a favor (EMA200 + EMA50) · el día cerró pegado a su "
                f"{'mínimo' if op['d'] > 0 else 'máximo'}\n"
                f"📍 {lado} al cierre del día {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"🎯 Puedes afinar la entrada en 15m a favor.\n"
                f"📊 Gana ~1 de cada 3, pero cada acierto paga 3 veces el riesgo (+0,25R por operación desde 2020).\n"
                f"⚠️ Arriesga poco por operación (1% o menos): habrá rachas de pérdidas.")
    if R.get("grupo") == "oro":
        return (f"🥇 ORO · 15m · REGLA VALIDADA (3 exámenes: 2021-2026)\n"
                f"📈 Tendencia a favor en 15m, 4H y diario · cansancio en contra: {GATILLO[R['v'][0]]}\n"
                f"📍 {lado} ahora {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"📊 Gana ~1 de cada 3, pero cada acierto paga 3 veces el riesgo (+0,1 a +0,3R por operación en 4 años).\n"
                f"⚠️ Arriesga poco por operación (1% o menos): habrá rachas de pérdidas.")
    if R.get("grupo") == "delorrio":
        return (f"⚡ DELORRIO · {op['m']} · {op['tf']} · 3er TOQUE EMA 30/50/100\n"
                f"📈 EMAs en armonía {'▲' if op['d'] > 0 else '▼'} · toques 1 y 2 válidos con impulsos que rompieron con cuerpo · "
                f"en el toque 3 rompió con cuerpo la vela anterior\n"
                f"📍 {lado} ahora {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])}) · detrás del toque 3\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"✅ A favor de la tendencia (15m/5m + 4H + diario)\n"
                f"⚠️ Estrategia de la clase, AÚN SIN EXAMEN: se mide en vivo. Lote mínimo.")
    if R.get("grupo") == "segundo_toque":
        x = op.get("s2") or {}
        col = pd.Timestamp(x["t_gatillo"]).tz_convert("America/Bogota").strftime("%H:%M") if x.get("t_gatillo") else ""
        return (f"🎯 2.º TOQUE · {op['m']} · {lado}\n"
                f"📈 Tendencia del 4H a favor {'▲' if op['d'] > 0 else '▼'}\n"
                f"1️⃣ 1.er toque (15m): {_px(x.get('nivel', op['sl']))} → impulso hasta {_px(x.get('ext', op['tp']))}\n"
                f"2️⃣ 2.º toque: volvió a la zona 50–100 % ({_px(x.get('zona', op['e']))})\n"
                f"3️⃣ Gatillo 3m{(' de las ' + col + ' (Colombia)') if col else ''}: rompió con cuerpo las 3 velas anteriores\n"
                f"📍 {lado} {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])}) · {'bajo' if op['d'] > 0 else 'sobre'} el extremo del toque\n"
                f"💰 TP1 2R {_px(x.get('tp2', op['tp']))} ({pct(x.get('tp2', op['tp']))}) · cierra la mitad\n"
                f"✅ TP2 3R {_px(op['tp'])} ({pct(op['tp'])}) · al ir +1R pasa el SL a la entrada\n"
                f"❌ Se anula si una vela de 15m cierra {'bajo' if op['d'] > 0 else 'sobre'} {_px(x.get('nivel', op['sl']))}\n"
                f"📊 Datos reales (30 días, 18 mercados): +0,14R por op con TP 2R · +0,21R con TP 3R (1.273 ops).\n"
                f"⚠️ Lote mínimo (1% o menos): habrá rachas de pérdidas.")
    if R.get("grupo") == "williams":                    # corto y claro (pedido del usuario)
        import williams as wl
        _v = lambda x: _px(wl.a_vantage(op['m'], x))   # 🏦 índices: precio de Vantage (contado)
        return (f"✅ WILLIAMS %R · {op['m']} · 30m{' · ⭐ FUERTE' if (op.get('wr') or {}).get('fuerte') else ''}\n"
                f"{lado} {_v(op['e'])}\n"
                + (f"{_cal}\n" if (_cal := _calidad_w(op)) else "")
                + ("🧲 En nivel OPS\n" if (op.get('wr') or {}).get('ops') else "")
                + ("📏 Bollinger apretado\n" if (op.get('wr') or {}).get('bb') else "")
                + (("〰️ Doble suelo (W)\n" if op['d'] > 0 else "〰️ Doble techo (M)\n") if (op.get('wr') or {}).get('wm') else "")
                + (f"🔵 Rechazó el número redondo {_px(op['wr']['redondo'])}\n" if (op.get('wr') or {}).get('redondo') is not None else "") +
                f"🛑 SL {_v(op['sl'])}\n"
                + (f"🎯 TP DOL {_v(op['tp'])}\n" if (op.get('wr') or {}).get('dol') else f"🎯 TP {_v(op['tp'])} (3R)\n")
                + (f"{_nv}\n" if (_nv := wl.nota_vantage(op['m'])) else "")
                + (f"{_rg}\n" if (_rg := _riesgo_w(op)) else "")
                + ("Riesgo según la calidad ☝️" if _calidad_w(op) else "Lote mínimo.")
                + "".join(f"\n📖 {x}" for x in ((op.get('wr') or {}).get('lec') or [])))
    if R.get("grupo") == "adx":
        return (f"📈 ORO · 1H · ADX · REGLA APROBADA (examen ciego 2026: +0,62R por operación)\n"
                f"📈 +DI {'sobre' if op['d'] > 0 else 'bajo'} −DI con ADX > 20 y subiendo · tendencia a favor en 1H, 4H y "
                f"diario · vela de confirmación a favor\n"
                f"📍 {lado} ahora {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"🎯 Puedes afinar la entrada en 15m a favor.\n"
                f"📊 Gana ~4 de cada 10 y cada acierto paga 3 veces el riesgo. En 2021-2024 salió plana.\n"
                f"⚠️ Lote mínimo (1% o menos).")
    if op.get("crt") and op["crt"].get("timing"):
        x = op["crt"]
        r_ = abs(op["e"] - op["sl"])
        col = lambda t: pd.Timestamp(t).tz_convert("America/Bogota").strftime("%H:%M")
        return (f"⏱️ CRT TIMING · {op['m']} · {lado}\n"
                f"1️⃣ Rango (vela del día anterior): máximo {_px(x['H'])} · mínimo {_px(x['L'])}\n"
                f"2️⃣ Bias: " + (f"una vela de 1H cerró {'fuera por arriba' if op['d'] > 0 else 'fuera por abajo'} → "
                                f"rompió el rango, va {'arriba' if op['d'] > 0 else 'abajo'}" if x.get("rompio") else
                                f"una vela de 1H barrió el {'mínimo' if op['d'] > 0 else 'máximo'} y cerró adentro → "
                                f"va al {'máximo' if op['d'] > 0 else 'mínimo'}") + "\n"
                f"3️⃣ Timing: la vela de 1H de las {x['hora']}:00 NY abrió EN CONTRA en sus primeros 15 min "
                f"(manipulación) y una vela de 5m rompió la estructura ({_px(x['ref'])})\n"
                f"📍 Entrada: {_px(op['e'])} (vela de 5m que cerró a las {col(pd.Timestamp(op['t']) + pd.Timedelta('5min'))} Colombia)\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])}) · detrás del {'mínimo' if op['d'] > 0 else 'máximo'} creado "
                f"({_px(x['ext'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}"
                + (" (1:3 fijo: no hay nivel por delante)" if x.get("rompio") and abs(rr - 3) < 0.01 else "") + "\n"
                f"🔒 Al ir 1R a favor ({_px(op['e'] + op['d'] * r_)}) mueve el SL a la entrada · se cierra a las "
                f"5:00 p. m. NY ({col(x['cierre'])} Colombia)\n"
                f"⚠️ Estrategia NUEVA, AÚN SIN EXAMEN con precios reales: se mide en vivo. Lote mínimo (1% o menos).")
    if op.get("crt"):
        x = op["crt"]
        return (f"📦 CRT RANGO 2 DÍAS · {op['m']} · {lado}\n"
                f"1️⃣ Rango (vela de 2 días): máximo {_px(x['H'])} · mínimo {_px(x['L'])}\n"
                f"2️⃣ Bias: barrió el {'mínimo' if op['d'] > 0 else 'máximo'} ({_px(x['ext'])}) "
                f"{x.get('dir') or 'con la tendencia diaria a favor'} → va hacia el {'máximo' if op['d'] > 0 else 'mínimo'}"
                f" (DOL {_px(op['tp'])})\n"
                f"3️⃣ Entrada: la vela de 15m volvió a cerrar DENTRO del rango ({_px(op['e'])})\n"
                f"4️⃣ ⏳ NO entres todavía: espera el mensaje ✔️ CRT CONFIRMADO (ruptura de estructura en 5m). Se espera "
                f"con paciencia hasta que termine la vela de 2 días; si no confirma, no hay operación.\n"
                f"📊 Estudio 2026: +0,25R por operación con la confirmación (97 operaciones, Oro, Bitcoin y Ethereum) · "
                f"Forex 2026: GBP/USD +0,34R · AUD/USD +0,26R · EUR/USD +0,12R por operación.\n"
                f"⚠️ Lote mínimo (1% o menos).")
    if op.get("regla") in ("V1", "F2", "E3"):
        cab = {"V1": f"🐘 VÉLEZ · {op['m']} · 15m · VELA ELEFANTE A FAVOR",
               "F2": f"🧭 F2 · {op['m']} · 1H · FRACTAL CON TENDENCIA",
               "E3": f"🐋 E3 · {op['m']} · 15m · ESCÁNER (tendencia 4/4)"}[op["regla"]]
        por = {"V1": "📈 Tendencia (EMA20 sobre EMA200) · retrocedió a la EMA20 · vela elefante a favor en la apertura de NY",
               "F2": "📈 Tendencia y clima a favor · vela fuerte o envolvente de 1H",
               "E3": "📈 Tendencia a favor en las 4 escalas · señal del escáner"}[op["regla"]]
        return (f"{cab}\n{por}\n"
                f"📍 {lado} · vela de la señal cerró en {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"📊 {CONFIRMA_TXT[op['regla']]}.\n"
                f"{_espera_conf(op)}"
                f"⚠️ Lote mínimo (1% o menos).")
    if op.get("regla") == "F4":
        return (f"🧭 F4 · {op['m']} · 15m · FRACTAL (2026: +0,49R por operación)\n"
                f"📈 Tendencia fuerte del 1H (índice ≥ 40) · clima D/2D no en contra · vela de giro a favor en 15m\n"
                f"📍 {lado} ahora {_px(op['e'])}\n"
                f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
                f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
                f"📊 Ganó en 2026 (+54R en 111 operaciones, sobre todo Ethereum y Oro), pero aún sin examen ciego completo.\n"
                f"{_espera_conf(op)}"
                f"⚠️ Lote mínimo (1% o menos).")
    return (f"✅ F6 · {op['m']} · 15m · REGLA VALIDADA\n"
            f"📈 Tendencia del 1H a favor · clima D/2D a favor · vela fuerte de 15m\n"
            f"📍 {lado} ahora {_px(op['e'])}\n"
            f"🛑 SL {_px(op['sl'])} ({pct(op['sl'])})\n"
            f"✅ TP {_px(op['tp'])} ({pct(op['tp'])}) · R:R 1:{rr:.1f}\n"
            f"📊 Examen ciego: gana ~1 de cada 3, pero cada acierto paga 3 veces el riesgo (+0,15R por operación).\n"
            f"{_espera_conf(op)}"
            f"⚠️ Arriesga poco por operación (1% o menos): habrá rachas de pérdidas.")


def mensaje_cierre(op, r, marcador_f6):
    ok = r > 0
    if gestion_crt(op) and op.get("conf") == "confirmado":
        m = metricas(marcador_f6) or dict(n=0, gana=0, total=0)
        if op["crt"].get("timing"):
            rr_ = abs(op["tp"] - op["e"]) / abs(op["e"] - op["sl"]) if op["e"] != op["sl"] else 0
            como = ("tocó el TP" if r > rr_ - 0.3 else "se cerró a las 5:00 p. m. NY" if abs(r) > 0.05 and r > -0.9
                    else "cerró en la entrada (SL asegurado)" if r > -0.5 else "tocó el SL")
            return (f"{'✅ SE CUMPLIÓ' if r > 0.05 else '❌ FALLÓ' if r <= -0.5 else '🟰 EN CERO'} · ⏱️ CRT Timing · "
                    f"{op['m']}\n📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {como} · {r:+.2f}R\n"
                    f"📊 Marcador CRT Timing en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · "
                    f"total {m['total']:+.1f}R")
        como = ("tocó el TP" if r > 1.5 and gestion_crt(op) == "be" else
                "cerró en el SL que fuimos subiendo" if r > 0.05 else
                "cerró en la entrada (SL asegurado)" if r > -0.5 else "tocó el SL")
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ' if r <= -0.5 else '🟰 EN CERO'} · 📦 CRT rango 2 días · {op['m']}"
                f"\n📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {como} · {r:+.2f}R\n"
                f"📊 Marcador CRT en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    m = metricas(marcador_f6) or dict(n=0, gana=0, total=0)
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "forex":
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · 💱 FOREX IBS diario · {op['m']}\n"
                f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP' if ok else 'tocó el SL'} · "
                f"{r:+.2f}R\n"
                f"📊 Marcador FOREX en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "oro":
        gat_ = GATILLO.get(REGLAS.get(op.get("regla"), {}).get("v", ("",))[0], "")
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · 🥇 ORO cansancio · 15m{' · ' + gat_ if gat_ else ''}\n"
                f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP' if ok else 'tocó el SL'} · "
                f"{r:+.2f}R\n"
                f"📊 Marcador ORO en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "delorrio":
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · ⚡ DELORRIO · {op['m']} · {op.get('tf', '')}\n"
                f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP' if ok else 'tocó el SL'} · "
                f"{r:+.2f}R\n"
                f"📊 Marcador DELORRIO en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "segundo_toque":
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · 🎯 2.º TOQUE · {op['m']}\n"
                f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP 3R' if ok else 'tocó el SL'} · "
                f"{r:+.2f}R\n"
                f"📊 Marcador 2.º TOQUE en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "williams":
        return (f"{'✅ GANÓ' if ok else '❌ PERDIÓ'} · WILLIAMS %R · {op['m']} · {r:+.1f}R\n"
                f"Marcador: {m['n']} ops · {m['total']:+.1f}R")
    if REGLAS.get(op.get("regla"), {}).get("grupo") == "adx":
        return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · 📈 ORO ADX · 1H\n"
                f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP' if ok else 'tocó el SL'} · "
                f"{r:+.2f}R\n"
                f"📊 Marcador ADX en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")
    k = op.get("regla", "F6") if op.get("regla") in ("F4", "F6", "V1", "F2", "E3", "C2") else "F6"
    k = {"V1": "🐘 VÉLEZ", "C2": "📦 CRT rango 2 días"}.get(k, k)
    return (f"{'✅ SE CUMPLIÓ' if ok else '❌ FALLÓ'} · {k} · {op['m']} · {op.get('tf', '15m')}\n"
            f"📍 {'COMPRA' if op['d'] > 0 else 'VENTA'} de {_px(op['e'])} · {'tocó el TP' if ok else 'tocó el SL'} · "
            f"{r:+.2f}R\n"
            f"📊 Marcador {k} en vivo: {m['n']} operaciones · gana {m['gana'] * 100:.0f}% · total {m['total']:+.1f}R")


# ─────────── 📒 operaciones de papel
def gestion_crt(op):
    """'correr' (a favor del 4H) · 'be' (contra el 4H: SL a la entrada tras 10 pips) · None (gestión de siempre)."""
    if not CRT_GESTION or not op.get("crt") or "afavor" not in op["crt"]:
        return None
    return "correr" if op["crt"]["afavor"] else "be"


def camino_crt(op, df, coste):
    """📦 Vela a vela desde la entrada con la gestión del CRT → (R o None si sigue abierta, SL vigente, evento).
    Vela que toca el SL = SL (primero). El SL se mueve con la vela YA cerrada, y vale desde la siguiente."""
    post = df[df.index > pd.Timestamp(op["t"])]
    e, d, sl0, tp = op["e"], op["d"], op["sl"], op["tp"]
    r = abs(e - sl0)
    if not r > 0:
        return 0.0, sl0, None
    g = gestion_crt(op)
    maxv = CRT_MAX_VELAS_CORRER if g == "correr" else MAX_VELAS
    if op["crt"].get("cierre"):                            # ⏱️ CRT Timing: todo se cierra a las 5:00 p. m. NY
        maxv = max(1, min(maxv, int((post.index < pd.Timestamp(op["crt"]["cierre"])).sum())))
    hs, ls, cs = (post[k].to_numpy(float)[:maxv] for k in ("high", "low", "close"))
    sl, activo, ev = sl0, False, None
    be = CRT_BE_R * r
    for i in range(len(hs)):
        h, l = hs[i], ls[i]
        if (l <= sl) if d > 0 else (h >= sl):
            return d * (sl - e) / r - coste / r, sl, ev
        if g != "correr" and ((h >= tp) if d > 0 else (l <= tp)):
            return abs(tp - e) / r - coste / r, sl, ev
        fav = (h - e) if d > 0 else (e - l)
        if g == "be" and not activo and fav >= be:
            activo, sl, ev = True, e, "be"
        if g == "correr":
            activo = activo or fav >= r
            k = i - 3
            if activo and k >= 3:
                if d > 0 and ls[k] == ls[k - 3:i + 1].min() and ls[k] > sl:
                    sl, ev = float(ls[k]), "sube"
                elif d < 0 and hs[k] == hs[k - 3:i + 1].max() and hs[k] < sl:
                    sl, ev = float(hs[k]), "sube"
    if len(hs) >= maxv:
        return d * (float(cs[maxv - 1]) - e) / r - coste / r, sl, ev
    return None, sl, ev


def resolver(op, df, coste):
    """R de una operación de papel (o None si sigue abierta). Primero SL o TP; vela con los dos = SL."""
    post = df[df.index > pd.Timestamp(op["t"])]
    e, d, sl, tp = op["e"], op["d"], op["sl"], op["tp"]
    r = abs(e - sl)
    if not r > 0:
        return 0.0
    for i, (h, l) in enumerate(zip(post.high.to_numpy(float), post.low.to_numpy(float)), 1):
        if (l <= sl) if d > 0 else (h >= sl):
            return -1.0 - coste / r
        if (h >= tp) if d > 0 else (l <= tp):
            return abs(tp - e) / r - coste / r
    if len(post) >= MAX_VELAS:
        return d * (float(post.close.iloc[MAX_VELAS - 1]) - e) / r - coste / r
    return None


def metricas(rs_):
    r = np.array(rs_, float)
    if not len(r):
        return None
    g, p_ = r[r > 0], r[r <= 0]
    pf = g.sum() / -p_.sum() if p_.sum() < 0 else float("inf")
    curva = np.r_[0, np.cumsum(r)]
    dd = float((np.maximum.accumulate(curva) - curva).max())
    return dict(n=len(r), exp=float(r.mean()), gana=float((r > 0).mean()), pf=float(pf), dd=dd, total=float(r.sum()))


def marcador(est):
    filas = []
    for k, R in REGLAS.items():
        m = metricas([x["r"] for x in est["hechas"] if x["regla"] == k])
        z = metricas([x["r_azar"] for x in est["hechas"] if x["regla"] == k and x.get("r_azar") is not None])
        abiertas = sum(1 for x in est["abiertas"] if x["regla"] == k)
        filas.append((m["exp"] if m else -9, k, R["nom"], m, z, abiertas))
    filas.sort(key=lambda f: -f[0])
    dias = (pd.Timestamp.now(tz="UTC") - pd.Timestamp("2026-12-10", tz="UTC")).days
    t = [f"🏆 TORNEO EN PAPEL (sin dinero) · día {dias} desde el {INICIO}"]
    for pos, (_, k, nom, m, z, ab) in enumerate(filas, 1):
        if not m:
            t.append(f"{pos}. {nom}\n   ⏳ aún sin operaciones cerradas · {ab} abiertas")
            continue
        vs = "" if not z else (" ✅ le gana al azar" if m["exp"] > z["exp"] else " ❌ no le gana al azar")
        linea = (f"{pos}. {nom}\n   n={m['n']} · {m['exp']:+.2f}R por operación · gana {m['gana'] * 100:.0f}% · "
                 f"PF {m['pf']:.2f} · drawdown {m['dd']:.1f}R · total {m['total']:+.1f}R")
        if z:
            linea += f"\n   🎲 gemela al azar: {z['exp']:+.2f}R{vs}"
        if ab:
            linea += f" · {ab} abiertas"
        t.append(linea)
    t.append("⚠️ Para fiarse hacen falta ~100 operaciones por regla y ganarle a su gemela al azar. Nada se ajusta "
             "mientras corre. Sigue con lote mínimo.")
    return "\n".join(t)


# ─────────── 🔄 la ronda (la llama la jefa cada 5 minutos)
_H1 = {}


def h1_largo(clave, bd):
    """1H con ~2 años (como el laboratorio): el clima de 4D y 8D necesita mucha historia. Se refresca cada hora."""
    import time
    v = _H1.get(clave)
    if v is None or time.time() - v[0] > 3600:
        m = bd.MERCADOS[clave]
        desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=900 if m.get("ccxt") else 700)
        df = bd.velas_ccxt(m["ccxt"], "1h", desde=desde) if m.get("ccxt") else None
        if df is None or len(df) < 3000:
            df = bd.velas_yf(m["yf"], "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=700))
        v = (time.time(), df)
        _H1[clave] = v
    base = v[1]
    # 🕐 La historia larga se baja 1 vez por hora; las velas RECIENTES se piden al cerrar cada vela de 1H (caché de
    # bd.obtener). Sin esto la última vela cerrada podía tener hasta ~1 hora de atraso (avisos de patrones y ADX tarde).
    try:
        rec = bd.obtener(clave, "1h")
    except Exception:  # noqa: BLE001
        rec = None
    if base is None or rec is None or rec.empty:
        return base if base is not None else rec
    d = pd.concat([base, rec[base.columns.intersection(rec.columns)]])
    return d[~d.index.duplicated(keep="last")].sort_index()


def _diario_yf(ticker):
    import ballena_dorada as bd
    return bd.velas_yf(ticker, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1000))


def ronda_forex(est, enviar, mandar=True, ahora=None, descargar=None, rng=None):
    """💱 X1 en los pares de FX_PARES: cierra las de papel y busca señal en la última vela DIARIA cerrada.
    Corre una vez por día UTC (si la descarga falla, lo reintenta en la próxima ronda)."""
    hoy = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
    hoy = hoy.tz_localize("UTC") if hoy.tzinfo is None else hoy
    dia = hoy.strftime("%Y-%m-%d")
    if est.get("fx_dia") == dia or hoy.hour < 1:              # 1 h de margen para que Yahoo cierre la vela del día
        return 0
    descargar = descargar or _diario_yf
    rng = rng or np.random.default_rng()
    nuevas, bajados = 0, 0
    for k, R in REGLAS.items():
        if R["tipo"] != "ibs_diario":
            continue
        for par, tick in FX_PARES.items():
            try:
                D = descargar(tick)
            except Exception:  # noqa: BLE001
                D = None
            if D is None or len(D) < 260:
                continue
            D = D[D.index.normalize() < hoy.normalize()]            # solo días YA cerrados
            if len(D) < 260:
                continue
            bajados += 1
            coste = 0.00025 * float(D.close.iloc[-1])                # spread prudente (doble que un bróker normal)
            for op in [o for o in est["abiertas"] if o["regla"] == k and o["m"] == par]:
                c_ = coste + SLIP * op["atr"]
                r = resolver(op, D, c_)
                if op.get("r_azar") is None:
                    op["r_azar"] = resolver(dict(op, d=op["da"], sl=op["e"] - op["da"] * abs(op["e"] - op["sl"]),
                                                 tp=op["e"] + op["da"] * abs(op["tp"] - op["e"])), D, c_)
                if r is not None and op.get("r_azar") is not None:
                    op["r"] = r
                    est["abiertas"].remove(op)
                    est["hechas"].append(op)
                    if R.get("avisar"):
                        marc = [x["r"] for x in est["hechas"] if REGLAS.get(x["regla"], {}).get("grupo") == R.get("grupo")]
                        enviar(mensaje_cierre(op, r, marc), mandar)
            kk = f"{k}|{par}"
            t = str(D.index[-1])
            if est["visto"].get(kk) == t:
                continue
            est["visto"][kk] = t
            if any(o["regla"] == k and o["m"] == par for o in est["abiertas"]):
                continue
            s = senal_ibs_diario(D, R["v"])
            if not s:
                continue
            extra = s[3] if len(s) > 3 else None
            d, sl, tp = s[:3]
            op_n = dict(regla=k, m=par, tf="1d", t=t, d=d, e=float(D.close.iloc[-1]), sl=sl, tp=tp,
                        atr=float(atr_w(D)[-1]), vol=1.0, da=int(rng.choice([-1, 1])), r_azar=None, avisado=True,
                        vela=_vela(D, d))
            est["abiertas"].append(op_n)
            est["ult"][kk] = t
            nuevas += 1
            if R.get("avisar"):
                enviar(mensaje_entrada(R, op_n), mandar)
    if bajados:
        est["fx_dia"] = dia
    return nuevas


# ⚡ Pedido del usuario (15-dic-2026): "que cuando lo encuentre me mande el mensaje de una, sin esperar los 5 min".
# Entre vuelta y vuelta, la jefa revisa SOLO el 2.º toque al cerrar cada vela de 3m. Para apagarlo: S2_RAPIDO = False.
S2_RAPIDO = True


def ronda_s2_rapida(mem, enviar, mandar=True, ahora=None, registrar=None, nombres=(), mercados=None, rng=None):
    """🎯 Revisión rápida del 2.º toque (gatillo de 3m) en todos los mercados abiertos. Abre la operación de papel y
    avisa al momento; la vuelta normal de 5 min la sigue y la cierra. Devuelve cuántas avisó."""
    import ballena_dorada as bd
    import segundo_toque as st2
    R = REGLAS.get("S2")
    if not S2_RAPIDO or not R:
        return 0
    rng = rng or np.random.default_rng()
    est = mem.d.setdefault("torneo", {"abiertas": [], "hechas": [], "visto": {}, "epi": {}, "ult": {}, "dia": ""})
    n = 0
    for nombre in nombres:
        if (R.get("mercados") and nombre not in R["mercados"]) or nombre not in mercados \
                or not bd.mercado_abierto(mercados[nombre][3], ahora):
            continue
        if any(o["regla"] == "S2" and o["m"] == nombre for o in est["abiertas"]):
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(h1_largo(clave, bd), "1h", ahora)
            d15 = bd.solo_cerradas(bd.historial(clave, "15m"), "15m", ahora)
            dg = st2.velas_3m(bd.MERCADOS[clave], bd)
            d15 = st2.completar_15m(d15, bd.MERCADOS[clave])                 # ⚡ minutos al instante (índices)
            s = st2.senal_ultima(d15, dg, h1, R["v"][0],
                                 ahora=pd.Timestamp(ahora) if ahora else pd.Timestamp.now(tz="UTC"))
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 🎯 2.º toque rápido {nombre}: {ex}", flush=True)
            continue
        if not s or est.setdefault("s2_gatillos", {}).get(nombre) == s[3]["t_gatillo"]:
            continue
        d, sl, tp, x = s
        est["s2_gatillos"][nombre] = x["t_gatillo"]
        cierre = pd.Timestamp(x["t_gatillo"]) + pd.Timedelta(minutes=3)
        t = str(cierre.floor("5min") - pd.Timedelta(minutes=5))      # la vuelta de 5m la sigue desde aquí
        op = dict(regla="S2", m=nombre, tf=R["tf"], t=t, d=d, e=x["e"], sl=sl, tp=tp, atr=float(atr_w(dg)[-1]), vol=1.0,
                  da=int(rng.choice([-1, 1])), r_azar=None, vela="", vh=float(dg.high.iloc[-1]),
                  vl=float(dg.low.iloc[-1]), s2=x, avisado=True)
        est["abiertas"].append(op)
        est.setdefault("ult", {})[f"S2|{nombre}"] = t
        n += 1
        if R.get("avisar"):
            enviar(mensaje_entrada(R, op), mandar)
    return n


def ronda(mem, enviar, mandar=True, ahora=None, registrar=None, nombres=(), mercados=None, spreads=None, rng=None):
    import ballena_dorada as bd
    rng = rng or np.random.default_rng()
    est = mem.d.setdefault("torneo", {"abiertas": [], "hechas": [], "visto": {}, "epi": {}, "ult": {}, "dia": ""})
    nuevas = 0
    for nombre in nombres:
        if nombre not in mercados or not bd.mercado_abierto(mercados[nombre][3], ahora):
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(h1_largo(clave, bd), "1h", ahora)
            dfs = {"1h": h1}
            if bd.MERCADOS[clave].get("ccxt") or any(R.get("tf") == "15m" for R in REGLAS.values()):
                dfs["15m"] = bd.solo_cerradas(bd.historial(clave, "15m"), "15m", ahora)
            if (any(R.get("tf") == "5m" for R in REGLAS.values()) or (VELAS_AVISOS and "15m" in VELAS_AVISOS_TFS)
                    or any(isinstance(v, tuple) and v[0] == "5m" for v in CONFIRMA_REGLAS.values())
                    or any(R.get("tipo") in ("crt_rango", "williams") for R in REGLAS.values())):   # 5️⃣ Williams usa 5m
                try:
                    dfs["5m"] = bd.solo_cerradas(bd.historial(clave, "5m"), "5m", ahora)
                except Exception as ex5:  # noqa: BLE001
                    print(f"  ! 🏆 Torneo {nombre} 5m: {ex5}", flush=True)
            if any(R.get("tipo") == "williams" for R in REGLAS.values()) and dfs.get("15m") is not None:
                import williams as wl                     # 📉📈 30m armadas con las de 15m cerradas
                dfs["30m"] = wl.velas_30m(dfs["15m"])
            if any(R.get("tipo") == "segundo_toque" for R in REGLAS.values()):
                try:                                      # 🎯 velas de 3 minutos para el gatillo del 2.º toque
                    import segundo_toque as st2
                    if "15m" not in dfs:
                        dfs["15m"] = bd.solo_cerradas(bd.historial(clave, "15m"), "15m", ahora)
                    dfs["3m"] = st2.velas_3m(bd.MERCADOS[clave], bd)
                except Exception as ex3:  # noqa: BLE001
                    print(f"  ! 🎯 2.º toque {nombre} 3m: {ex3}", flush=True)
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 🏆 Torneo {nombre}: {ex}", flush=True)
            continue
        sp = (spreads or {}).get(nombre, bd.MERCADOS[clave].get("spread", 0.0))   # el spread de tu bróker
        # 1) cerrar operaciones de papel de este mercado
        for op in [o for o in est["abiertas"] if o["m"] == nombre]:
            df = dfs.get(op["tf"])
            if df is None or df.empty:
                continue
            if op.get("crt") and op.get("conf") in (None, "esperando"):      # 📦 CRT: se opera SOLO si confirma
                try:
                    st_, mc_, nueva = confirmacion_mss_dia(op, dfs.get("5m"), ahora)
                except Exception as exc:  # noqa: BLE001
                    print(f"  ! 📦 CRT {nombre}: {exc}", flush=True)
                    continue
                if st_ == "esperando":
                    continue
                if st_ != "confirmado":
                    est["abiertas"].remove(op)            # sin confirmación no hay operación (no cuenta)
                    print(f"  📦 CRT {nombre}: {st_} (no se opera)", flush=True)
                    continue
                op["conf"] = "confirmado"
                op["t"], op["e"], op["sl"], op["tp"] = nueva
                if op.get("avisado", True) and mc_:
                    enviar(mc_, mandar)
                print(f"  ✔️ 📦 CRT {nombre}: confirmado", flush=True)
                continue
            if op["regla"] in CONFIRMA_REGLAS and op.get("avisado") and op.get("conf") is None and "vh" in op:
                try:
                    esp_ = CONFIRMA_REGLAS[op["regla"]]
                    op["conf"], mc_ = confirmacion_op(op, df, esp_, ahora,
                                                      dm=dfs.get(esp_[0]) if isinstance(esp_, tuple) else None)
                    if mc_:
                        enviar(mc_, mandar)
                    if op["conf"] == "esperando":
                        op["conf"] = None
                    else:
                        print(f"  ✔️ {op['regla']} {nombre}: confirmación → {op['conf']}", flush=True)
                except Exception as exc:  # noqa: BLE001
                    print(f"  ! ✔️ {op['regla']} {nombre}: {exc}", flush=True)
            coste = sp + SLIP * op["atr"] * (3.0 if op.get("vol", 1.0) > 1.5 else 1.0)
            if gestion_crt(op) and op.get("conf") == "confirmado":       # 📦 CRT: dejar correr / SL a la entrada
                r, sl_v, ev_ = camino_crt(op, df, coste)
                if r is None and abs(sl_v - op.get("sl_vivo", op["sl"])) > 1e-12:
                    op["sl_vivo"] = sl_v
                    if op.get("avisado", True) and REGLAS.get(op["regla"], {}).get("avisar"):
                        lado_ = "COMPRA" if op["d"] > 0 else "VENTA"
                        enviar((f"🔒 {'⏱️ CRT Timing' if op['crt'].get('timing') else '📦 CRT'} · {op['m']} · {lado_} de {_px(op['e'])}\n"
                                f"Ya va {CRT_BE_R:g}R a favor (1:{CRT_BE_R:g}) → MUEVE EL SL A LA ENTRADA ({_px(sl_v)}). "
                                f"Así ya no pierdes.") if ev_ == "be" else
                               (f"🏃 📦 CRT · {op['m']} · {lado_} de {_px(op['e'])} · déjala correr\n"
                                f"⬆️ SUBE EL SL a {_px(sl_v)} (detrás del último {'bajo' if op['d'] > 0 else 'alto'}"
                                f" de 15m). Ganancia asegurada: {op['d'] * (sl_v - op['e']) / abs(op['e'] - op['sl']):+.2f}R"),
                               mandar)
            else:
                r = resolver(op, df, coste)
            if op.get("r_azar") is None:
                op["r_azar"] = resolver(dict(op, d=op["da"], sl=op["e"] - op["da"] * abs(op["e"] - op["sl"]),
                                             tp=op["e"] + op["da"] * abs(op["tp"] - op["e"])), df, coste)
            if r is not None and op.get("r_azar") is not None:
                op["r"] = r
                est["abiertas"].remove(op)
                est["hechas"].append(op)
                Rr = REGLAS.get(op["regla"], {})
                if op["regla"] in ("W30", "W30P", "W30H"):  # 🧪/📒 examen en vivo: queda en el registro de Actions
                    mp = [x["r"] for x in est["hechas"] if x["regla"] == op["regla"]]
                    print(f"  {'🧪' if op['regla'] in ('W30P', 'W30H') else '📒'} {op['regla']} {op['m']}: cerró {r:+.2f}R"
                          f" (azar {op['r_azar']:+.2f}R) · {len(mp)} ops · {sum(mp):+.2f}R", flush=True)
                if Rr.get("avisar") and op.get("avisado", True):
                    if Rr.get("grupo"):
                        marc = [x["r"] for x in est["hechas"] if REGLAS.get(x["regla"], {}).get("grupo") == Rr["grupo"]
                                and x.get("avisado")]
                    else:
                        marc = [x["r"] for x in est["hechas"] if x["regla"] == op["regla"]]
                    enviar(mensaje_cierre(op, r, marc), mandar)
        # 1b) 🕯️ aviso de cada patrón de velas, en cada temporalidad de VELAS_AVISOS_TFS, al cerrar la vela
        # 💱 donde hay una fuente con el precio del bróker (oro = XAUUSD al contado), los patrones se leen ahí
        dfv, nota_v = dfs, None
        if VELAS_PRECIO_BROKER and VELAS_AVISOS:
            try:
                import fuente_spot as fs
                if nombre in fs.FUENTES:
                    alt = {tf: fs.velas(nombre, tf, ahora=ahora) for tf in ("1h", "15m", "5m")}
                    if all(v is not None for v in alt.values()) and nombre in fs.CONTADO:   # índice en vivo → contado
                        off = fs.ajuste(nombre, ahora, base=alt["15m"])
                        if off is not None:
                            alt = {tf: fs.correr(v, off) for tf, v in alt.items()}
                    if all(v is not None for v in alt.values()):
                        dfv, nota_v = alt, ""
                    elif nombre in fs.CONTADO and fs.ajuste(nombre, ahora) is not None:     # respaldo: futuros corridos
                        off = fs.ajuste(nombre, ahora)
                        dfv, nota_v = {tf: fs.correr(v, off) for tf, v in dfs.items()}, ""
                    else:
                        print(f"  ! 💱 {nombre}: sin precio del bróker, uso los datos de siempre", flush=True)
                elif nombre in fs.CONTADO:                        # índices: futuros corridos al contado
                    off = fs.ajuste(nombre, ahora)
                    if off is not None:
                        dfv, nota_v = {tf: fs.correr(v, off) for tf, v in dfs.items()}, ""
                    else:
                        print(f"  ! 💱 {nombre}: sin ajuste al contado, uso los futuros", flush=True)
            except Exception as exs:  # noqa: BLE001
                print(f"  ! 💱 {nombre}: {exs}", flush=True)
        for tfv in (VELAS_AVISOS_TFS if VELAS_AVISOS else ()):
            dv = dfv.get(tfv)
            if dv is None or len(dv) <= 300:
                continue
            kv, tv = ("VELA|" if tfv == "1h" else f"VELA{tfv}|") + nombre, str(dv.index[-1])
            if est["visto"].get(kv) == tv:
                continue
            # la vela se arma con sus velas menores YA CERRADAS (1H = 4 de 15m · 15m = 3 de 5m): si Yahoo todavía no
            # trae la última, no se avisa nada y se vuelve a mirar en la próxima ronda, nunca con la vela a medias
            sub = _VELA_MENOR.get(tfv)
            mn = dfv.get(sub) if sub else None
            if VELAS_VELA_COMPLETA and mn is not None and len(mn):
                ini, fin = dv.index[-1], dv.index[-1] + pd.Timedelta(tfv)
                if mn.index[-1] < fin - pd.Timedelta(sub):
                    print(f"  🕯️ {nombre} {tfv}: la vela de {ini} aún no está completa: espero", flush=True)
                    continue
                q = mn[(mn.index >= ini) & (mn.index < fin)]
                if len(q):
                    dv = dv.copy()
                    dv.loc[ini, ["open", "high", "low", "close"]] = [float(q.open.iloc[0]), float(q.high.max()),
                                                                     float(q.low.min()), float(q.close.iloc[-1])]
            est["visto"][kv] = tv
            try:
                import velas_japonesas as vj
                if tfv == "1h":
                    cv = dv.close.astype(float)
                    e2 = cv.ewm(span=200, adjust=False).mean()
                    t2 = 1 if (cv.iloc[-1] > e2.iloc[-1] and e2.iloc[-1] > e2.iloc[-49]) else (
                        -1 if (cv.iloc[-1] < e2.iloc[-1] and e2.iloc[-1] < e2.iloc[-49]) else 0)
                    tend = t2 if t2 and _tend_htf(cv, "1D", 50, 5, dv.index[-1]) == t2 else 0
                else:
                    tend = tend_triple(dv, dfv.get("1h", h1))     # 15m: tendencia triple (15m + 4H + diario)
                ahora_ = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
                ahora_ = ahora_.tz_localize("UTC") if ahora_.tzinfo is None else ahora_
                cierre = dv.index[-1] + pd.Timedelta(tfv)
                tarde = (ahora_ - cierre) > pd.Timedelta(minutes=VELAS_MAX_ATRASO_MIN.get(tfv, 20))
                pl = []
                mv_ = "" if tarde else vj.aviso(dv.iloc[-300:], nombre, tfv.upper(), tend=tend,
                                                solo_tend=VELAS_SOLO_A_FAVOR, vela_t=dv.index[-1],
                                                tf_delta=pd.Timedelta(tfv), plan=pl, nota_fuente=nota_v,
                                                firme_tol=VELAS_FIRME_TOL if VELAS_FIRME else None)
                if tarde:
                    print(f"  🕯️ {nombre} {tfv}: vela de {dv.index[-1]} llegó tarde ({ahora_ - cierre}): no se avisa", flush=True)
                if mv_:
                    enviar(mv_, mandar)
                    if pl:                                        # se guarda para seguirlo y para el resumen de la noche
                        est.setdefault("velas_hoy", []).append(dict(pl[0], mercado=nombre, tf=tfv, estado="abierto",
                                                                    t=str(cierre), ult=None,
                                                                    vh=float(dv.high.iloc[-1]), vl=float(dv.low.iloc[-1]),
                                                                    conf="esperando"))
            except Exception as ex:  # noqa: BLE001
                print(f"  ! 🕯️ Velas {nombre} {tfv}: {ex}", flush=True)
        # 1c) 🕯️ cómo van los avisos de patrones ya enviados en este mercado
        for av in est.get("velas_hoy", []):
            if av["mercado"] != nombre or av["estado"] in ("TP2", "SL"):
                continue
            try:
                import velas_japonesas as vj
                if vj.VELAS_CONFIRMA and av.get("conf") == "esperando":       # ✅ mensaje de confirmación
                    av["conf"], mc_ = vj.confirmacion(av, dfv.get(av["tf"]), dfv.get(_VELA_MENOR.get(av["tf"])), ahora)
                    if mc_:
                        enviar(mc_, mandar)
                    if av["conf"] != "esperando":
                        print(f"  ✅ {nombre} {av['tf']} {av['nom']}: confirmación → {av['conf']}", flush=True)
                av["estado"], ult = vj.seguir_plan(av, dfv.get(av["tf"]), dfv.get(_VELA_MENOR.get(av["tf"])))
                av["ult"] = ult if ult is not None else av.get("ult")
            except Exception as ex:  # noqa: BLE001
                print(f"  ! 🕯️ Seguir {nombre}: {ex}", flush=True)
        # 2) nuevas señales (solo con una vela nueva)
        for k, R in REGLAS.items():
            tf = R.get("tf") or ESCALERAS[R["esc"]]["tf"]
            if R["tipo"] == "fractal" and R["esc"] == "A" and not bd.MERCADOS[clave].get("ccxt"):
                continue
            if R["tipo"] == "ibs_diario":
                continue                                   # va en ronda_forex (velas diarias de Yahoo)
            if R.get("mercados") and nombre not in R["mercados"]:
                continue                                   # reglas medidas en un solo mercado                                   # el exacto de 15m solo donde el laboratorio lo midió
            df = dfs.get(tf)
            if df is None or len(df) < be.N_ESC + be.N_BASE + 45:
                continue
            kk = f"{k}|{nombre}"
            t = str(df.index[-1])
            if est["visto"].get(kk) == t:
                continue
            est["visto"][kk] = t
            if any(o["regla"] == k and o["m"] == nombre for o in est["abiertas"]):
                continue
            if est["ult"].get(kk) and int((df.index > pd.Timestamp(est["ult"][kk])).sum()) < ESPERA:
                continue
            try:
                if R["tipo"] == "fractal":
                    s = senal_fractal(tabla(df.iloc[-3000:], h1, R["esc"]), R["v"])
                elif R["tipo"] == "rsi2":
                    s = senal_rsi2(df.iloc[-3000:], h1, R["v"])
                elif R["tipo"] == "cansancio":
                    s = senal_cansancio(df.iloc[-3000:], h1, R["v"])
                elif R["tipo"] == "delorrio":
                    import delorrio as dl
                    s = dl.senal_ultima(df, R["v"][0])
                    if s and DELORRIO_SOLO_A_FAVOR and tend_triple(df, h1) != s[0]:
                        s = None                           # pedido: solo cuando va acorde a la tendencia
                elif R["tipo"] == "segundo_toque":
                    import segundo_toque as st2
                    s = st2.senal_ultima(st2.completar_15m(dfs.get("15m"), bd.MERCADOS[clave]), dfs.get("3m"), h1, R["v"][0],
                                         ahora=pd.Timestamp(ahora) if ahora else pd.Timestamp.now(tz="UTC"))
                    if s and est.setdefault("s2_gatillos", {}).get(nombre) == s[3]["t_gatillo"]:
                        s = None                           # ese gatillo de 3m ya se avisó
                    elif s:
                        est["s2_gatillos"][nombre] = s[3]["t_gatillo"]
                elif R["tipo"] == "williams":
                    import williams as wl
                    import segundo_toque as st2
                    ed_ = wl.estado_diario(h1)                    # 📆 tendencia del día (una vez por ronda)
                    tend = lambda t_: wl.tendencia(h1, t_, ed_)   # 4H + diario en la misma dirección
                    w4 = lambda t_: wl.wr_4h(h1, t_)              # 🕐 filtro del %R en 4H
                    wd = lambda t_: wl.wr_diario(h1, t_)          # 📅 filtro del %R diario (nivel 12 · ⭐ 20)
                    e5 = lambda dd_, t_: wl.ema5_ok(dfs.get("5m"), dd_, t_)   # 5️⃣ confirmación EMA 50 en 5m
                    if R.get("terreno") == "presente":    # 🧪 W30H: presente manda, pasado acompaña (papel)
                        s = wl.senal_ultima(df, wl.tend_presente(df, h1), R["v"][0], e5_en=e5)
                    else:
                        s = wl.senal_ultima(df, tend, R["v"][0], w4_en=w4, wd_en=wd, e5_en=e5)
                    dt_ = wl.toque_ahora(df, tend(df.index[-1]), w4_en=w4, wd_en=wd)
                    t_c = df.index[-1] + (df.index[-1] - df.index[-2])
                    if s:                                  # 📖 lectura del gráfico (solo informa)
                        s[3]["lec"] = wl.lectura(df, s[0])
                        s[3]["redondo"] = wl.redondo(nombre, s[0], s[3].get("ext"), float(df.close.iloc[-1]))  # 🔵
                    if s and s[3].get("ext") is not None:  # 🧲 ¿el extremo cayó sobre un nivel OPS fuerte?
                        s[3]["ops"] = wl.cerca_ops(dfs.get("5m"), t_c, s[3]["ext"], s[3].get("atr"))
                    tc_ = tend(df.index[-1])
                    dc_ = wl.cruce_ahora(df, tc_) if wl.AVISO_CRUCE else 0
                    if (not s and dc_ and R.get("avisar") and wl.ok_4h(dc_, w4(t_c)) and wl.nivel_diario(dc_, wd(t_c))):
                        enviar(wl.con_lectura(wl.mensaje_cruce(nombre, dc_, _px(float(df.close.iloc[-1])), wl.recorrido(df, dc_), _px),
                                             wl.lectura(df, dc_)), mandar)   # 🔔 cruzó
                    if not s and dt_ and R.get("avisar"):  # 🟡 tocó el extremo: aviso corto para prepararse
                        enviar(wl.mensaje_preparate(nombre, dt_, _px(float(df.close.iloc[-1]))), mandar)
                elif R["tipo"] == "adx":
                    s = senal_adx(df.iloc[-3000:], h1, R["v"])
                elif R["tipo"] == "velez":
                    s = senal_velez(df.iloc[-1500:], R["v"])
                elif R["tipo"] == "crt_rango":
                    s = senal_crt_rango(df.iloc[-8000:], R["v"])
                elif R["tipo"] == "crt_timing":
                    s = senal_crt_timing(df.iloc[-4000:], R["v"], nombre)
                else:
                    s = senal_escaner(df.iloc[-1100:], R["v"], est["epi"].setdefault(kk, {}))
            except Exception as ex:  # noqa: BLE001
                print(f"  ! 🏆 Torneo {k} {nombre}: {ex}", flush=True)
                continue
            if not s:
                continue
            extra = s[3] if len(s) > 3 else None
            d, sl, tp = s[:3]
            a = float(atr_w(df)[-1])
            x_vol = 1.0
            try:
                x_vol = float(be.medir_tv(df.iloc[-(be.N_ESC + be.N_BASE + 45):])["vol"])
            except Exception:  # noqa: BLE001
                pass
            est["abiertas"].append(dict(regla=k, m=nombre, tf=tf, t=t, d=d, e=float(df.close.iloc[-1]), sl=sl, tp=tp,
                                        atr=a, vol=x_vol, da=int(rng.choice([-1, 1])), r_azar=None,
                                        vela=_vela(df, d), vh=float(df.high.iloc[-1]), vl=float(df.low.iloc[-1])))
            if extra and extra.get("segundo_toque"):    # 🎯 entra al cierre de la vela de 3m del gatillo
                est["abiertas"][-1].update(e=extra["e"], s2=extra)
            elif extra and extra.get("williams"):     # 📉📈 entra al cierre de la vela de giro (ya es la entrada)
                est["abiertas"][-1].update(wr=extra)
                if k in ("W30", "W30P", "W30H"):         # 🧪/📒 examen en vivo: queda en el registro de Actions
                    print(f"  {'🧪' if k in ('W30P', 'W30H') else '📒'} {k} {nombre}: {'COMPRA' if d > 0 else 'VENTA'} {float(df.close.iloc[-1]):.5g} SL {sl:.5g} TP {tp:.5g}",
                          flush=True)
            elif extra:
                est["abiertas"][-1].update(crt=extra, vl=extra["ext"] if d > 0 else float(df.low.iloc[-1]),
                                           vh=extra["ext"] if d < 0 else float(df.high.iloc[-1]), conf=None)
                if extra.get("timing"):
                    est["abiertas"][-1]["conf"] = "confirmado"    # ⏱️ la entrada ya es la confirmación (MSS 5m)
            est["ult"][kk] = t
            nuevas += 1
            if R.get("avisar"):
                op_n = est["abiertas"][-1]
                repetida = R.get("grupo") and any(
                    o is not op_n and o["m"] == nombre and o["d"] == d and REGLAS.get(o["regla"], {}).get("grupo") == R["grupo"]
                    for o in est["abiertas"])
                op_n["avisado"] = not repetida             # un solo aviso por idea: los tres gatillos del Oro no se repiten
                if not repetida:
                    enviar(mensaje_entrada(R, op_n), mandar)
    # 3) 💱 Forex diario (una vez al día, con la vela diaria ya cerrada)
    try:
        nuevas += ronda_forex(est, enviar, mandar, ahora)
    except Exception as ex:  # noqa: BLE001
        print(f"  ! 🏆 Torneo Forex: {ex}", flush=True)
    # 4) marcador diario
    hoy = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
    # 🌙 resumen de los patrones de velas del día, a las VELAS_RESUMEN_HORA de Colombia
    if VELAS_RESUMEN:
        try:
            hu = hoy.tz_localize("UTC") if hoy.tzinfo is None else hoy
            co = hu.tz_convert("America/Bogota")
            dia_co = co.strftime("%Y-%m-%d")
            if co.hour >= VELAS_RESUMEN_HORA and est.get("velas_resumen_dia") != dia_co:
                est["velas_resumen_dia"] = dia_co
                del_dia = [a for a in est.get("velas_hoy", [])
                           if pd.Timestamp(a["t"]).tz_convert("America/Bogota").strftime("%Y-%m-%d") == dia_co]
                if del_dia:
                    import velas_japonesas as vj
                    enviar(vj.resumen_noche(del_dia, co.strftime("%d-%m-%Y")), mandar)
                est["velas_hoy"] = [a for a in est.get("velas_hoy", [])        # se guardan 3 días como máximo
                                    if hu - pd.Timestamp(a["t"]) < pd.Timedelta(days=3)]
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 🌙 Resumen de patrones: {ex}", flush=True)
    if hoy.hour >= HORA_MARCADOR and est.get("dia") != hoy.strftime("%Y-%m-%d"):
        est["dia"] = hoy.strftime("%Y-%m-%d")
        enviar(marcador(est), mandar)
    mem.guardar()
    return nuevas
