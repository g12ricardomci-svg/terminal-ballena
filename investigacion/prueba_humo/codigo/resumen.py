import pandas as pd, numpy as np
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/humo"
NPZ = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino/trabajo/m1/EURUSD.npz"
z = np.load(NPZ); t = z["t"]
def velas(ts, antes=3, despues=3):
    k = np.searchsorted(t, int(pd.Timestamp(ts).value // 60_000_000_000))
    for j in range(k - antes, k + despues + 1):
        print(f"  {'>' if j == k else ' '} {pd.Timestamp(t[j]*60, unit='s')}  O {z['o'][j]:.5f} H {z['h'][j]:.5f} L {z['l'][j]:.5f} C {z['c'][j]:.5f}")
# medias horarias para la senal
tt = pd.to_datetime(t * 60, unit="s"); s = pd.Series(z["c"], index=tt)
s = s["2017-10-01":"2019-03-31"]
Hc = s.groupby(s.index.floor("h")).last()
s10 = Hc.rolling(10).mean(); s30 = Hc.rolling(30).mean()
for suf in ["", "_con_filtro"]:
    b = pd.read_csv(f"{OUT}/trades_b{suf}.csv", parse_dates=["senal", "t_ent", "t_sal"])
    n = len(b); g = (b.neto_pips > 0).sum()
    print(f"== {suf or 'sin filtro horario'}: n={n} TP={int((b.motivo=='TP').sum())} SL={int((b.motivo=='SL').sum())} ganadoras(neto>0)={g} acierto={g/n:.1%}")
    print(f"   bruto {b.bruto_pips.sum():.1f} pips = {b.bruto_pips.sum()/20:.2f} R | coste {b.coste_pips.sum():.1f} pips = {b.coste_pips.sum()/20:.2f} R "
          f"(medio {b.coste_pips.mean():.3f} pips = {b.coste_pips.mean()/20:.4f} R) | neto {b.neto_pips.sum():.1f} pips = {b.neto_pips.sum()/20:.2f} R (medio {b.neto_R.mean():+.4f} R)")
    print("   noches por trade:", b.noches.value_counts().sort_index().to_dict(), " huecos SL (bruto distinto de -20/+40):",
          int(((b.bruto_pips != -20) & (b.bruto_pips != 40)).sum()), " largos/cortos", (b.dir == 1).sum(), (b.dir == -1).sum(),
          " entradas 21-24h UTC", int((b.t_ent.dt.hour >= 21).sum()))
    print("   coste por componente: spread 1.2 + desliz 2x0.2 = 1.6 pips/trade fijo; noches", b.noches.sum(), "x 1.2 =", round(b.noches.sum()*1.2, 1))
b = pd.read_csv(f"{OUT}/trades_b.csv", parse_dates=["senal", "t_ent", "t_sal"])
for nombre, r in (("PRIMER", b.iloc[0]), ("ULTIMO", b.iloc[-1])):
    print(f"\n#### {nombre} TRADE\n", r.to_string())
    sg = r.senal; i = Hc.index.get_loc(sg)
    print(f"  SMA10/SMA30 vela previa {Hc.index[i-1]}: {s10.iloc[i-1]:.6f}/{s30.iloc[i-1]:.6f}  vela senal {sg}: {s10.iloc[i]:.6f}/{s30.iloc[i]:.6f} (cierre {Hc.iloc[i]:.5f})")
    print("  velas 1m alrededor de la ENTRADA:"); velas(r.t_ent)
    print("  velas 1m alrededor de la SALIDA:"); velas(r.t_sal)
