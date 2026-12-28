# -*- coding: utf-8 -*-
"""🧪 Manda UN mensaje de prueba del 3 en 1 con el mismo código del bot (27-dic-2026: "manda un mensaje de prueba").
Usa la última señal real de Bitcoin 15m que tenga TP. Es una señal ya pasada: el mensaje lo dice. No toca la memoria del bot.
    python prueba_3en1.py            → solo lo muestra
    python prueba_3en1.py --enviar   → lo manda a Telegram
"""
import sys

import pandas as pd

import ballena_analista as a
import maquina_tiempo as mt
import tres_en_uno as t3


def main(mandar):
    nombre, tf = "Bitcoin", "15m"
    mt.preparar([nombre], [tf])
    df, paso = a.velas_3en1(nombre, tf), pd.Timedelta(minutes=t3.MIN_TF[tf])
    senales = [s for s in t3.calcular(df)["sucesos"] if s["tipo"] == "senal" and s["i"] >= t3.MIN_VELAS][::-1]
    if not senales:
        sys.exit("No hay señales recientes para la prueba")

    def con_tp(s):
        r = mt.leer(nombre, tf, s["d"], s["favor"], df.iloc[:s["i"] + 1])
        return bool(r and r["tp"])
    s = next((x for x in senales if con_tp(x)), senales[0])
    ts = df.index[s["i"]]
    cierre = ts + paso
    cab = f"🧪 PRUEBA, no operar · señal ya pasada del {cierre.tz_convert('America/Bogota'):%d/%m a las %H:%M}\n"

    def velas(c, x):
        return df.iloc[:s["i"] + 1] if x == tf else a.velas_3en1(c, x, cierre)
    n = t3._ronda_tf({"ult": str(ts - paso)}, nombre, nombre, tf, lambda m, x: a.enviar_3en1(cab + m, x), mandar, velas,
                     a.bd.fmt, cierre + pd.Timedelta(seconds=5), maquina=mt.texto)
    print("CHATS:", len(a.chats_jefa()), "· MENSAJES:", n)
    if n != 1:
        sys.exit("La prueba no salió")


if __name__ == "__main__":
    main("--enviar" in sys.argv)
