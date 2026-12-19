"""Revisión visual 4b: 10 señales reales al azar del tramo DECIDIR, SIN mostrar lo que pasó después de la entrada.
Sorteo (semilla 20261219, escrita en el prerregistro): orden de temporalidades fijo
[15m, 1H, 4H, 15m, 1H, 4H, 15m, 1H, 4H, 1H]; para cada una se sortea una señal 'operada' de esa temporalidad entre los
mercados que aún no han salido. El gráfico se corta en la vela de la señal; a la derecha solo se proyectan los niveles.
Uso: python3 casos.py"""
import pickle
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from comun import preparar, FIN_DEC, TRAB, REPO, SEMILLA, minuto, CRIPTO

ORDEN = ["15m", "1H", "4H", "15m", "1H", "4H", "15m", "1H", "4H", "1H"]
VENTANA = 90
PROY = 14


def sortear(S):
    rng = np.random.default_rng(SEMILLA)
    usados = set()
    elegidas = []
    for tf in ORDEN:
        pool = [s for s in S if s["tf"] == tf and s["estado"] == "operada" and s["m"] not in usados]
        pool.sort(key=lambda s: (s["m"], s["t_fin"]))
        s = pool[int(rng.integers(len(pool)))]
        usados.add(s["m"])
        elegidas.append(s)
    return elegidas


def fmt(m, x):
    return f"{x:,.2f}" if x >= 1000 else f"{x:.3f}" if x >= 20 else f"{x:.5f}"


def dibujar(s, n):
    m, tf = s["m"], s["tf"]
    desde = minuto("2009-01-01") if m not in CRIPTO else None
    d, V = preparar(m, tf, desde=desde, hasta=FIN_DEC)
    b = s["barra"]
    assert int(V["fin"][b]) == s["t_fin"]
    a0 = max(0, b - VENTANA + 1)
    x = np.arange(a0, b + 1)
    fig, ax = plt.subplots(figsize=(13, 7.2), dpi=110)
    fig.patch.set_facecolor("white")
    # velas (solo hasta la vela de la señal)
    for i in x:
        o, h, l, c = V["O"][i], V["H"][i], V["L"][i], V["C"][i]
        col = "#26a69a" if c >= o else "#ef5350"
        ax.plot([i, i], [l, h], color=col, lw=0.8, zorder=3)
        ax.add_patch(Rectangle((i - 0.35, min(o, c)), 0.7, max(abs(c - o), 1e-12), color=col, zorder=4))
    xr = b + PROY
    # FVG vivos
    etiquetas_fvg = []
    for z in s["fvg"]:
        top, bot, dr, born = z
        x0 = max(born - 2, a0)
        tocado = (dr == s["dir"]) and abs((bot if dr == 1 else top) - s["zona"]) < 1e-12
        col = "#00c853" if dr == 1 else "#ff1744"
        ax.add_patch(Rectangle((x0 - 0.5, bot), xr - x0, top - bot, facecolor=col, alpha=0.30 if tocado else 0.12,
                               edgecolor=col, lw=2.0 if tocado else 0.8, zorder=1))
        etiquetas_fvg.append((xr - 0.3, (top + bot) / 2, ("FVG ▲" if dr == 1 else "FVG ▼") + (" (tocado)" if tocado else ""),
                              col))
    # liquidez viva
    for z in s["bsl"]:
        ax.hlines(z[0], max(z[1], a0), xr, color="#ff9100", lw=1.0, ls=":", zorder=2)
        ax.text(max(z[1], a0), z[0], f" {z[2]} {fmt(m, z[0])}", fontsize=6.5, color="#e65100", va="bottom", clip_on=True)
    for z in s["ssl"]:
        ax.hlines(z[0], max(z[1], a0), xr, color="#0091ea", lw=1.0, ls=":", zorder=2)
        ax.text(max(z[1], a0), z[0], f" {z[2]} {fmt(m, z[0])}", fontsize=6.5, color="#01579b", va="top", clip_on=True)
    # medias (solo hasta la señal)
    ax.plot(x, V["ema144"][x], color="#ff9800", lw=1.2, label="EMA 144")
    ax.plot(x, V["fast"][x], color="#00bcd4", lw=1.2, label="IA rápida EMA(EMA(c,13),8)")
    ax.plot(x, V["slow"][x], color="#e040fb", lw=1.2, label="IA lenta EMA(EMA(c,200),2)")
    # barrido a favor
    ub = s["ult_barrido"]
    if ub is not None and b - ub <= 20 and ub >= a0:
        yb = V["L"][ub] if s["dir"] == 1 else V["H"][ub]
        ax.annotate("barrido", (ub, yb), xytext=(ub, yb - s["dir"] * 1.2 * s["atr"]), fontsize=7,
                    ha="center", arrowprops=dict(arrowstyle="->", color="#555"), color="#555")
    # niveles proyectados
    R = s["risk"]
    niveles = [("ENTRY", s["entry"], "#455a64", "--"), ("SL", s["sl"], "#d50000", "-")]
    for k, (T, src) in enumerate(zip((s["tp1"], s["tp2"], s["tp3"]), s["src"])):
        niveles.append((f"TP{k + 1} {src} {abs(T - s['entry']) / R:.1f}R", T, "#2e7d32", "-"))
    for nom, y, col, ls in niveles:
        ax.hlines(y, b, xr, color=col, lw=1.4, ls=ls, zorder=5)
        ax.text(xr + 0.3, y, f"{nom}  {fmt(m, y)}", fontsize=8, color=col, va="center", zorder=6)
    ax.axvline(b + 0.5, color="#9e9e9e", lw=0.8, ls="-.")
    ax.annotate("BUY" if s["dir"] == 1 else "SELL", (b, s["L"] if s["dir"] == 1 else s["H"]),
                xytext=(b, (s["L"] - 1.5 * s["atr"]) if s["dir"] == 1 else (s["H"] + 1.5 * s["atr"])),
                ha="center", fontsize=9, fontweight="bold", color="white",
                bbox=dict(boxstyle="round", fc="#26a69a" if s["dir"] == 1 else "#ef5350"),
                arrowprops=dict(arrowstyle="->", color="#333"))
    # rango vertical: velas + niveles
    ys = [V["L"][x].min(), V["H"][x].max(), s["sl"], s["tp3"]]
    pad = 0.05 * (max(ys) - min(ys))
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_xlim(a0 - 1, xr + 9)
    y0, y1 = ax.get_ylim()
    for xt, yt, tt, col in etiquetas_fvg:
        if y0 < yt < y1:
            ax.text(xt, yt, tt, fontsize=7, ha="right", va="center", color=col, zorder=6)
    ax.text(b + 0.7, y0, " aquí se corta:\n no se muestra\n el después", fontsize=7, color="#757575", va="bottom")
    # eje x con fechas
    ticks = list(range(a0, b + 1, max(1, VENTANA // 8)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([pd.Timestamp(int(V["ini"][i]) * 60, unit="s").strftime("%d-%b %H:%M") for i in ticks],
                       fontsize=7, rotation=0)
    ax.tick_params(axis="y", labelsize=7)
    ax.grid(alpha=0.15)
    ck = s["ck"]
    nombres = ["Intención (mayoría FVG)", "Lado EMA 144", "IA rápida vs lenta", "Barrido ≤ 20 velas",
               "Temporalidad mayor (EMA50)"]
    txt = "\n".join(f"{'SÍ' if bool(c) else 'no'}  {nm}" for nm, c in zip(nombres, ck))
    txt += (f"\nPuntos: {s['score']}/5 (mínimo 3)\nFVG vivos ▲{s['nUp']} / ▼{s['nDn']}"
            f"\nRiesgo: {R / s['atr']:.2f} ATR\nTP3 = {abs(s['tp3'] - s['entry']) / R:.1f} R (mínimo 2)")
    ax.text(0.01, 0.99, txt, transform=ax.transAxes, fontsize=8, va="top", family="DejaVu Sans",
            bbox=dict(boxstyle="round", fc="white", ec="#bdbdbd", alpha=0.92), zorder=10)
    fecha = pd.Timestamp(s["t_fin"] * 60, unit="s").strftime("%Y-%m-%d %H:%M UTC")
    ax.set_title(f"Caso {n} · {m} {tf} · {'BUY' if s['dir'] == 1 else 'SELL'} {s['score']}/5 · señal al cierre {fecha}"
                 f"  (Mapa Jefa v7.0, modo Confluencia, inputs por defecto)", fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.05), ncol=3, fontsize=7, frameon=False)
    out = f"{REPO}/casos_v7_{n}.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


if __name__ == "__main__":
    with open(f"{TRAB}/senales_decidir.pkl", "rb") as f:
        S = pickle.load(f)
    el = sortear(S)
    for n, s in enumerate(el, 1):
        out = dibujar(s, n)
        print(n, s["m"], s["tf"], pd.Timestamp(s["t_fin"] * 60, unit="s"), "BUY" if s["dir"] == 1 else "SELL",
              f"{s['score']}/5", s["src"], out)
