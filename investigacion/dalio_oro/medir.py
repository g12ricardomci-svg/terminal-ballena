# Medicion unica del preregistro investigacion/preregistro_dalio_oro_dolar.md (18-dic-2026). python3 -I medir.py GOLD_JSON DXY_JSON
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/revision_fx_diario/codigo')
import fxd
O = '/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/dalio_oro/'
INI, CORTE, FIN = pd.Timestamp('2010-01-01'), pd.Timestamp('2022-02-24'), pd.Timestamp('2026-11-30')
VENT, BLOQ, NREP, SEED = 120, 20, 2000, 20261218

def yahoo(path):
    j = json.load(open(path))['chart']['result'][0]
    tz = j['meta'].get('exchangeTimezoneName', 'America/New_York')
    d = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert(tz).tz_localize(None).normalize()
    s = pd.Series(j['indicators']['quote'][0]['close'], index=d, dtype=float).dropna()
    return s[~s.index.duplicated(keep='last')].sort_index()

oro = yahoo(sys.argv[1])
# DXY: JSON Yahoo completo, o (modo degradado) CSV parcial con columna c -> solo control de calidad, dolar = EURUSD invertido
PARCIAL = sys.argv[2].endswith('.csv')
dxy = pd.read_csv(sys.argv[2], index_col=0, parse_dates=True)['c'].dropna() if PARCIAL else yahoo(sys.argv[2])
out = {'oro_rango': [str(oro.index.min().date()), str(oro.index.max().date())],
       'dxy_rango': [str(dxy.index.min().date()), str(dxy.index.max().date())]}

# --- control de calidad: DXY vs inversa de EURUSD HistData (corte 22 UTC). Se reconstruye desde los zips sin tocar la cache.
eu = fxd.diario(fxd.m1('EURUSD')).close
qc = pd.concat([dxy, 1 / eu], axis=1, join='inner').dropna(); qc.columns = ['dxy', 'inv_eur']
rq = np.log(qc).diff().dropna(); rq = rq[(rq.index >= INI) & (rq.index <= FIN)]
qc_corr = rq.corr().iloc[0, 1]
out['qc'] = dict(corr=round(qc_corr, 4), n=len(rq), desde=str(rq.index.min().date()), hasta=str(rq.index.max().date()),
                 eurusd_hasta=str(eu.index.max().date()))
dolar_nombre = 'DXY'
dolar = dxy
if qc_corr < 0.8:
    dolar, dolar_nombre = 1 / eu, 'EURUSD invertido'
if PARCIAL:
    dolar, dolar_nombre = 1 / eu, 'EURUSD invertido (DXY de Yahoo no disponible: 429; QC solo con DXY 2015-06..2022-12)'
out['dolar_usado'] = dolar_nombre

# --- rendimientos log en dias comunes
px = pd.concat([oro, dolar], axis=1, join='inner').dropna(); px.columns = ['oro', 'usd']
r = np.log(px).diff().dropna()
r = r[(r.index >= INI) & (r.index <= FIN)]
A = r[r.index < CORTE].values; B = r[r.index >= CORTE].values
out['n'] = dict(A=len(A), B=len(B), A_rango=[str(r.index[r.index < CORTE].min().date()), str(r.index[r.index < CORTE].max().date())],
                B_rango=[str(r.index[r.index >= CORTE].min().date()), str(r.index[r.index >= CORTE].max().date())])

def rollcorr(x, y, w=VENT):
    c = lambda v: np.concatenate([[0.], np.cumsum(v)])
    sx, sy, sxx, syy, sxy = c(x), c(y), c(x * x), c(y * y), c(x * y)
    S = lambda s: s[w:] - s[:-w]
    mx, my = S(sx) / w, S(sy) / w
    cov = S(sxy) / w - mx * my; vx = S(sxx) / w - mx * mx; vy = S(syy) / w - my * my
    return cov / np.sqrt(vx * vy)

h1 = lambda m: np.median(rollcorr(m[:, 0], m[:, 1]))
h2 = lambda m: 100 * np.mean((m[:, 0] > 0) & (m[:, 1] > 0))

def boot(m, rng):
    n = len(m); k = int(np.ceil(n / BLOQ))
    st = rng.integers(0, n - BLOQ + 1, k)
    idx = (st[:, None] + np.arange(BLOQ)).ravel()[:n]
    return m[idx]

rng = np.random.default_rng(SEED)
bs = np.empty((NREP, 2))
for i in range(NREP):
    a, b = boot(A, rng), boot(B, rng)
    bs[i] = [h1(b) - h1(a), h2(b) - h2(a)]
res = {}
for j, (nom, f, umbral) in enumerate([('H1', h1, 0.15), ('H2', h2, 3.0)]):
    va, vb = f(A), f(B); d = vb - va; lo, hi = np.percentile(bs[:, j], [2.5, 97.5])
    res[nom] = dict(A=round(va, 4), B=round(vb, 4), dif=round(d, 4), ic95=[round(lo, 4), round(hi, 4)], umbral=umbral,
                    pasa=bool(d >= umbral and (lo > 0 or hi < 0)))
out['hipotesis'] = res

# --- descriptivos
beta = lambda m: np.cov(m[:, 0], m[:, 1])[0, 1] / np.var(m[:, 1], ddof=1)
out['beta'] = dict(A=round(beta(A), 3), B=round(beta(B), 3))
out['corr_anual'] = {int(y): round(g.corr().iloc[0, 1], 3) for y, g in r.groupby(r.index.year)}
o = oro[oro.index <= FIN]; fin_ano = o.groupby(o.index.year).last()
out['oro_rend_anual_pct'] = {int(y): round(100 * (fin_ano[y] / fin_ano[y - 1] - 1), 1) for y in fin_ano.index if y >= 2010}
out['nota'] = ('Corr. movil 120d calculada dentro de cada periodo (sin ventanas que crucen el corte). Bootstrap por bloques moviles '
               'de 20 dias, remuestreando cada periodo por separado, 2000 replicas, semilla %d, IC percentil. H2 = %% de dias con '
               'rend. oro > 0 y rend. dolar > 0. 2026 del oro: hasta 30-nov.' % SEED)
json.dump(out, open(O + 'resultado.json', 'w'), indent=1, ensure_ascii=False)
r.to_csv(O + 'rendimientos_comunes.csv')
print(json.dumps(out, indent=1, ensure_ascii=False))
