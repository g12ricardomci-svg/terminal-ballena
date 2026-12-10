"""Revisa (solo lectura, sin Telegram) el estado del aviso de Oro 1H: velas de 1H y 15m desde el aviso."""
import pandas as pd
import ballena_analista as a
import ballena_dorada as bd
import ballena_escaner as be

ENT, SL, TP = 3720.94, 3695.28, 3758.19
k = a.registrar("Oro (XAU)")
h1 = bd.solo_cerradas(bd.historial(k, "1h"), "1h")
m15 = bd.solo_cerradas(bd.historial(k, "15m"), "15m")
print("fuente:", bd.MERCADOS[k])
d = (h1.close - ENT).abs()
i = int(d.to_numpy().argmin())
t0 = h1.index[i]
print(f"vela 1H del aviso: {t0} close={h1.close.iloc[i]:.2f} (dif {d.iloc[i]:.2f})")
print("== 1H desde 5 velas antes ==")
print(h1.iloc[max(0, i - 5):][["open", "high", "low", "close"]].round(2).to_string())
post = h1[h1.index > t0]
print(f"max desde aviso {post.high.max():.2f}  min {post.low.min():.2f}  ultimo {h1.close.iloc[-1]:.2f}")
ab = {"t": str(t0), "dir": 1, "entrada": ENT, "sl": SL, "tp": TP, "cuando": ""}
print("resultado 1H:", be.revisar_abierto(ab, h1))
print("== 15m desde la vela del aviso ==")
s = m15[m15.index >= t0 - pd.Timedelta(hours=1)]
x = s[["open", "high", "low", "close"]].round(2)
l, c = s.low.to_numpy(), s.close.to_numpy()
x["giro_up"] = [False] + [bool(l[j] < l[j - 1] and c[j] > l[j - 1]) for j in range(1, len(s))]
print(x.to_string())
try:
    x15 = be.medir_como_tv(m15)
    print("15m ahora:", be.corto(x15), "media50", round(x15["media50"], 2), "atr", round(x15["atr"], 2))
except Exception as e:
    print("15m medir:", e)
