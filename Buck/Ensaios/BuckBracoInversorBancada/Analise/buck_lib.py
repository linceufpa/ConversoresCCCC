"""
buck_lib.py -- parametros, modelo medio, simulacao chaveada, ARX e OE.
Usado por buck_modelo_arx.py (ensaio simulado) e ident_real.py (ensaio real).

Buck assincrono (braco A da BOOSTXL-3PHGANINV, chave superior chaveando,
inferior desligada): modelo medio em malha aberta + identificacao ARX.

Entrada: razao ciclica d (CMPA/TBPRD).  Saida: Vo medido pelo ADC
(divisor 27k/3k + C1 100 nF).

Se existir Analise/prbs_buck_d30.csv (t_s,duty,vo_V) -> usa dados REAIS.
Caso contrario simula o ensaio do firmware (dados SIMULADOS).
Uso:  python3 -I Analise/buck_modelo_arx.py   (a partir da pasta EnsaiosBuck)
"""
import json, os, sys
import numpy as np
from scipy.linalg import expm
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
plt.style.use(os.path.join(ROOT, "scripts", "nova.mplstyle"))
NAVY, RED, GREEN, ORANGE = "#1B365D", "#D0473B", "#2E9C6B", "#D27A22"

# ------------------------------------------------------------ parametros
Fs, D0, Vs = 20e3, 0.30, 30.0
C, L, R = 41.666667e-6, 470e-6, 10.0
R1, R2, C1 = 27e3, 3e3, 100e-9
VF = 2.5            # queda da conducao reversa do GaN (chave inferior OFF) [V] -- ESTIMADA
FATOR = (R1 + R2) / R2          # 10
VREF, NADC = 3.3, 4095.0
Ts = 1.0 / Fs
tau = (R1 * R2 / (R1 + R2)) * C1   # polo do sensor: 270 us
N, DIV = 1500, int(os.environ.get('DIV', 5))
AMP = float(os.environ.get('AMP', 0.02))   # amplitude do PRBS (firmware: PRBS_AMP)

# ------------------------------------------------------- modelo medio
w0 = 1 / np.sqrt(L * C); zeta = 1 / (2 * R * C * w0)
Vo0 = D0 * (Vs + VF) - VF; IL0 = Vo0 / R
Kdc = Vs + VF
dIL = (Vs - Vo0) * D0 * Ts / L
Lcrit = (1 - D0) * R / (2 * Fs)
# Gvd(s) = Kdc w0^2/(s^2+2 zeta w0 s+w0^2);  sensor H = 1/(tau s+1)
num_p = [Kdc * w0**2]; den_p = [1, 2 * zeta * w0, w0**2]
num_m = num_p; den_m = np.polymul(den_p, [tau, 1])         # planta x sensor
Ac = np.array([[0, -1 / L, 0], [1 / C, -1 / (R * C), 0], [0, 1 / tau, -1 / tau]])
Bc = np.array([[Kdc / L], [0], [0]])
Cc = np.array([[0, 0, 1.0]])
Ad, Bd, Cd, _, _ = signal.cont2discrete((Ac, Bc, Cc, 0), Ts, "zoh")

def modelo_discreto():
    """G(z) = z^-1 * ZOH[planta*sensor]  (atraso de 1 amostra do CMPA em sombra)."""
    n, d, _ = signal.cont2discrete((num_m, den_m), Ts, "zoh")
    n = np.trim_zeros(np.atleast_1d(n.squeeze()), "f")
    return n, d

# ------------------------------------------- simulacao do chaveamento
def seg_exp(dur, mode):
    a = np.zeros((4, 4)); a[:3, :3] = Ac
    # ON: diL/dt=(Vs-vo)/L ; OFF (diodo/GaN reverso): (-VF-vo)/L
    a[0, 3] = (Vs if mode else -VF) / L
    return expm(a * dur)

def prbs(n, amp=None):
    amp = AMP if amp is None else amp
    LOW, HIGH = D0 - amp, D0 + amp
    lfsr, pre, d, out = 0x3FF, 0, D0, []
    for _ in range(n):
        if pre == 0:
            fb = ((lfsr >> 9) ^ (lfsr >> 6)) & 1
            lfsr = ((lfsr << 1) | fb) & 0x3FF
            d = HIGH if fb else LOW
            pre = DIV - 1
        else:
            pre -= 1
        out.append(d)
    return np.array(out)

def seg_dcm(dur):
    """iL=0 (diodo/GaN bloqueado): vo e vf decaem pela carga."""
    a = np.zeros((4, 4)); a[:3, :3] = Ac; a[0, :] = 0
    return expm(a * dur)

def seg_off(z, dur):
    """OFF com bloqueio em iL=0 (DCM). Retorna estado, fracao de tempo em DCM."""
    z1 = seg_exp(dur, 0) @ z
    if z1[0] >= 0:
        return z1, 0.0
    lo, hi = 0.0, dur                      # iL cruza zero em algum instante
    for _ in range(40):
        mid = (lo + hi) / 2
        if (seg_exp(mid, 0) @ z)[0] > 0: lo = mid
        else: hi = mid
    zc = seg_exp(lo, 0) @ z; zc[0] = 0.0
    return seg_dcm(dur - lo) @ zc, (dur - lo) / dur

def simula(u, seed=1, dcm=True):
    """u[k] = duty escrito apos a amostra k (carrega em ZRO k+1: vale no periodo k+1)."""
    rng = np.random.default_rng(seed)
    z = np.array([IL0, Vo0, Vo0, 1.0]); y = np.zeros(len(u)); iLmin = 1e9; nd = 0
    cache = {}
    def E(dur, m):
        key = (round(dur * 1e12), m)
        if key not in cache: cache[key] = seg_exp(dur, m)
        return cache[key]
    for k in range(len(u)):
        pin = z[2] / FATOR + rng.normal(0, 0.5 * VREF / NADC)    # ruido 0,5 LSB
        code = np.clip(np.round(pin / VREF * NADC), 0, NADC)
        y[k] = code * VREF / NADC * FATOR
        d = u[k - 1] if k > 0 else D0       # duty vigente no periodo k -> k+1
        dcm_p = False
        for dur, m in ((d * Ts / 2, 1), ((1 - d) * Ts, 0), (d * Ts / 2, 1)):
            if dur <= 0: continue
            if m == 0 and dcm:
                z, fr = seg_off(z, dur); dcm_p |= fr > 0
            else:
                z = E(dur, m) @ z
            iLmin = min(iLmin, z[0])
        nd += dcm_p
    return y, iLmin, nd / len(u)

# ------------------------------------------------------------ ARX (MQ)
def arx_fit(u, y, na, nb, nk):
    n0 = max(na, nb + nk - 1)
    rows = []; tgt = []
    for k in range(n0, len(y)):
        rows.append(np.r_[-y[k - np.arange(1, na + 1)], u[k - nk - np.arange(nb)]])
        tgt.append(y[k])
    th, *_ = np.linalg.lstsq(np.array(rows), np.array(tgt), rcond=None)
    return th[:na], th[na:]

def arx_sim(a, b, nk, u):
    y = np.zeros(len(u))
    for k in range(len(u)):
        s = 0.0
        for i, ai in enumerate(a, 1):
            if k - i >= 0: s -= ai * y[k - i]
        for j, bj in enumerate(b):
            if k - nk - j >= 0: s += bj * u[k - nk - j]
        y[k] = s
    return y

def fit_pct(y, yh):
    return 100 * (1 - np.linalg.norm(y - yh) / np.linalg.norm(y - np.mean(y)))

def arx_pred1(a, b, nk, u, y):
    """Predicao UM passo a frente do ARX: usa as saidas MEDIDAS passadas."""
    yp = np.zeros(len(y))
    for k in range(len(y)):
        s_ = 0.0
        for i, ai in enumerate(a, 1):
            if k - i >= 0: s_ -= ai * y[k - i]
        for j, bj in enumerate(b):
            if k - nk - j >= 0: s_ += bj * u[k - nk - j]
        yp[k] = s_
    return yp

# ------------------------------------------------------------- OE
# y_k = B(q)/F(q) u_{k-nk} + e_k : o ruido entra direto na saida.
# Preditor = simulacao (usa as saidas SIMULADAS passadas) -> nao linear em theta.
from scipy.signal import lfilter
from scipy.optimize import least_squares

def oe_sim(f, b, nk, u):
    return lfilter(np.r_[np.zeros(nk), b], np.r_[1, f], u)

def oe_fit(u, y, nb, nf, nk, n_sm=20):
    """1) chute = ARX; 2) Steiglitz-McBride (filtra u, y por 1/F e refaz o ARX);
       3) Gauss-Newton/Levenberg-Marquardt no erro de simulacao."""
    f, b = arx_fit(u, y, nf, nb, nk)
    for _ in range(n_sm):
        if np.max(abs(np.roots(np.r_[1, f]))) >= 1: break
        uf = lfilter([1], np.r_[1, f], u); yf = lfilter([1], np.r_[1, f], y)
        f_new, b = arx_fit(uf, yf, nf, nb, nk)
        if np.max(abs(np.roots(np.r_[1, f_new]))) >= 1: break
        f = f_new
    res = lambda th: y - oe_sim(th[:nf], th[nf:], nk, u)
    sol = least_squares(res, np.r_[f, b], method="lm")
    return sol.x[:nf], sol.x[nf:]

