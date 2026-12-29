# -*- coding: utf-8 -*-
"""🧪 Manda UN mensaje de prueba del 4 en 1 con el mismo código del bot: la última señal real de Bitcoin, ya pasada, y lo dice.
    python prueba_4en1.py            → solo lo muestra
    python prueba_4en1.py --enviar   → lo manda a Telegram
"""
import sys

import ballena_analista as a
import cuatro_en_uno as c4
import maquina_tiempo as mt


def main(mandar):
    nombre = "Bitcoin"
    for tf in c4.TFS:
        mt.preparar([nombre], [tf], calc=c4.casos)
        df = a.velas_3en1(nombre, tf)
        senales = c4.calcular(df) if df is not None else []
        if senales:
            s = senales[-1]
            ts = df.index[s["i"]]
            cab = f"🧪 PRUEBA, no operar · señal ya pasada del {ts.tz_convert('America/Bogota'):%d/%m}\n"
            ok = a.enviar_4en1(cab + c4.texto(nombre, tf, s, ts, a.bd.fmt), mandar)
            print("CHATS:", len(a.chats_jefa()), "· ENVIADO:", ok)
            sys.exit(0 if ok else "La prueba no salió")
    sys.exit("No hay señales recientes para la prueba")


if __name__ == "__main__":
    main("--enviar" in sys.argv)
