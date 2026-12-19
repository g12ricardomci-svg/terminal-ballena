import pandas as pd, numpy as np
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/humo"
z = np.load("/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino/trabajo/m1/EURUSD.npz"); t = z["t"]
b = pd.read_csv(f"{OUT}/trades_b.csv", parse_dates=["senal", "t_ent", "t_sal"])
mi = lambda ts: int(np.searchsorted(t, int(pd.Timestamp(ts).value // 60_000_000_000)))
for nombre, r in (("primer", b.iloc[0]), ("ultimo", b.iloc[-1])):
    k, x = mi(r.t_ent), mi(r.t_sal)
    print(nombre, "minutos recorridos", x - k + 1, "max H antes de salida", z["h"][k:x].max(), "min L antes de salida", z["l"][k:x].min(),
          "SL", r.sl_graf, "TP", r.tp_graf)
print(b[(b.bruto_pips != -20) & (b.bruto_pips != 40)][["senal","dir","t_ent","o_ent","sl_graf","t_sal","sal","bruto_pips","neto_pips"]].to_string())
for ts in b[(b.bruto_pips != -20) & (b.bruto_pips != 40)].t_sal:
    k = mi(ts)
    for j in (k-1, k):
        print("  ", pd.Timestamp(t[j]*60, unit="s"), z["o"][j], z["h"][j], z["l"][j], z["c"][j])
# mismos minutos SL y TP en la misma vela?
