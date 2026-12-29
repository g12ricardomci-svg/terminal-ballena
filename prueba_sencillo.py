# -*- coding: utf-8 -*-
"""🧪 Manda UN mensaje de prueba del 3 en 1 sencillo con el mismo código del bot: la última señal real de Bitcoin, ya pasada, y lo dice.
    python prueba_sencillo.py            → solo lo muestra
    python prueba_sencillo.py --enviar   → lo manda a Telegram
"""
import sys

import ballena_analista as a
import sencillo_3en1 as s3


def main(mandar):
    nombre, tf = "Bitcoin", "15m"
    df = a.velas_3en1(nombre, tf)
    senales = s3.calcular(df) if df is not None else []
    if not senales:
        sys.exit("No hay señales recientes para la prueba")
    s = senales[-1]
    ts = df.index[s["i"]]
    cab = f"🧪 PRUEBA, no operar · señal ya pasada del {ts.tz_convert('America/Bogota'):%d/%m}\n"
    ok = a.enviar_3en1(cab + s3.texto(nombre, tf, s, ts, a.bd.fmt), mandar)
    print("CHATS:", len(a.chats_jefa()), "· ENVIADO:", ok)
    sys.exit(0 if ok else "La prueba no salió")


if __name__ == "__main__":
    main("--enviar" in sys.argv)
