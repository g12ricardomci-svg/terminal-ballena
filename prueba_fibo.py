# -*- coding: utf-8 -*-
"""🧪 Manda UN mensaje de prueba de FIBO con el mismo código del bot: el último aviso real de Bitcoin, ya pasado, y lo dice.
    python prueba_fibo.py            → solo lo muestra
    python prueba_fibo.py --enviar   → lo manda al Telegram principal
"""
import sys

import ballena_analista as a
import fibo_v61 as f


def main(mandar):
    nombre, tf = "Bitcoin", "15m"
    df, h1 = a.velas_3en1(nombre, tf), a.velas_3en1(nombre, "1h")
    if df is None or h1 is None:
        sys.exit("No hay velas para la prueba")
    senales = f.senales(nombre, f.fotos(nombre, df, h1, a.velas_3en1(f.COMPARA[nombre], tf)))
    if not senales:
        sys.exit("No hay señales recientes para la prueba")
    s = senales[-1]
    ts = df.index[s["i"]]
    cab = f"🧪 PRUEBA, no operar · señal ya pasada del {ts.tz_convert('America/Bogota'):%d/%m}\n"
    ok = a.enviar_fibo(cab + f.texto(nombre, tf, s, ts, a.bd.fmt), mandar)
    print("CHATS:", len(a.bd._chats()[:1]), "· ENVIADO:", ok)
    sys.exit(0 if ok else "La prueba no salió")


if __name__ == "__main__":
    main("--enviar" in sys.argv)
