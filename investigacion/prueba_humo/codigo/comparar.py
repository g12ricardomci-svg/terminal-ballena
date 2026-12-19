import sys, pandas as pd, numpy as np
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/humo"
for suf in ["", "_con_filtro"]:
    a = pd.read_csv(f"{OUT}/trades_a{suf}.csv", parse_dates=["senal", "t_ent", "t_sal"])
    b = pd.read_csv(f"{OUT}/trades_b{suf}.csv", parse_dates=["senal", "t_ent", "t_sal"])
    k = a.merge(b, on="senal", how="outer", suffixes=("_a", "_b"), indicator=True)
    both = k[k._merge == "both"]
    same = ((both.dir_a == both.dir_b) & (both.t_ent_a == both.t_ent_b) & (both.t_sal_a == both.t_sal_b) &
            (both.salida == both.motivo) & (np.abs(both.neto_pips_a - both.neto_pips_b) < 1e-6))
    print(suf or "sin_filtro", "a", len(a), "b", len(b), "comunes", len(both), "identicos", int(same.sum()),
          "solo_a", int((k._merge == "left_only").sum()), "solo_b", int((k._merge == "right_only").sum()),
          "max|dneto| pips", float(np.abs(both.neto_pips_a - both.neto_pips_b).max()))
    if (~same).any(): print(both[~same].T)
