# -*- coding: utf-8 -*-
"""
PROYECCION 2: mas IA de proyeccion de otros paises/laboratorios, con el MISMO examen que estudio_proyeccion.py
(precios reales, 15m/1H/4H/1D, cuenta 2026, comparada con lo simple):
  - Sundial (Universidad Tsinghua, China; ICML 2025 oral) - thuml/sundial-base-128m
  - Moirai 2.0 (Salesforce, EE. UU./Singapur)              - Salesforce/moirai-2.0-R-small
No envia nada.
"""
import numpy as np

import estudio_proyeccion as ep


def cargar_modelos():
    import torch
    M = {}
    try:
        from transformers import AutoModelForCausalLM
        sd = AutoModelForCausalLM.from_pretrained("thuml/sundial-base-128m", trust_remote_code=True)
        sd.eval()

        def s(X, h):
            with torch.no_grad():
                out = sd.generate(torch.tensor(X, dtype=torch.float32), max_new_tokens=h, num_samples=20)
            return np.median(np.asarray(out)[:, :, h - 1], axis=1)
        s(np.random.rand(2, ep.CTX).astype(np.float32) + 1, 2)
        M["Sundial (Tsinghua)"] = s
        print("✅ Sundial cargado", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"❌ Sundial: {type(e).__name__} {e}", flush=True)
    try:
        from uni2ts.model.moirai2 import Moirai2Forecast, Moirai2Module
        mod = Moirai2Module.from_pretrained("Salesforce/moirai-2.0-R-small")
        cache = {}

        def mo(X, h):
            if h not in cache:
                cache[h] = Moirai2Forecast(module=mod, prediction_length=h, context_length=ep.CTX, target_dim=1,
                                           feat_dynamic_real_dim=0, past_feat_dynamic_real_dim=0)
            q = cache[h].predict(past_target=[x for x in X])
            q = np.asarray(q)
            return q[:, q.shape[1] // 2, h - 1] if q.ndim == 3 else q[:, h - 1]
        mo(np.random.rand(2, ep.CTX).astype(np.float32) + 1, 2)
        M["Moirai 2.0 (Salesforce)"] = mo
        print("✅ Moirai 2.0 cargado", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"❌ Moirai 2.0: {type(e).__name__} {e}", flush=True)
    return M


if __name__ == "__main__":
    ep.cargar_modelos = cargar_modelos
    ep.main()
