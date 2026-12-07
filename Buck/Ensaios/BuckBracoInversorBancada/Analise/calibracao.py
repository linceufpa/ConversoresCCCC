"""
Calibracao do ADC e curva estatica com multimetro (Vs = 30 V, 25/11/2026).
Firmware v3, MODO_ENSAIO 1 (medicao continua), duty_manual = 0,20 / 0,25 / 0,30.

Uso:  python3 -I Analise/calibracao.py
Saidas: imgs/curva_estatica.png, Analise/calibracao.json
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

# medidas (multimetro no capacitor; pino_media e vo_media lidos no CCS)
d_m   = np.array([0.20, 0.25, 0.30])
vo_mm = np.array([3.50, 4.88, 6.30])      # multimetro [V]
pino  = np.array([0.72, 0.94, 1.15])      # pino_media [V]
vo_adc10 = np.array([7.38, 9.47, 11.59])  # vo_media com fator 10 (firmware v2)

cal_g, cal_o = np.polyfit(pino, vo_mm, 1)            # Vo = cal_g * pino + cal_o
s_, c_ = np.polyfit(d_m, vo_mm, 1)                   # Vo = s_ * d + c_
VF_m = -c_ * Vs / (s_ + c_)                          # CCM: Vo = k[d(Vs+VF) - VF]
k_m = s_ / (Vs + VF_m); r_m = R * (1 / k_m - 1)

# patamares do ensaio 2 (calibrado), se existir
pat = None
arq2 = os.path.join(ROOT, "dados", "Testeident_02.csv")
if os.path.exists(arq2):
    v = np.loadtxt(arq2, skiprows=1); n = len(v) // 3; u2, y2 = v[n:2 * n], v[2 * n:]
    ch = np.r_[0, np.flatnonzero(np.diff(u2) != 0) + 1, n]
    pl = {}
    for a_, b_ in zip(ch[:-1], ch[1:]):
        if b_ - a_ >= 25: pl.setdefault(round(u2[a_], 2), []).append(y2[b_ - 8:b_].mean())
    pat = {k: float(np.mean(v_)) for k, v_ in pl.items()}

fig, ax = plt.subplots(figsize=(10, 5.2))
dd = np.linspace(0.15, 0.35, 50)
ax.plot(dd, dd * Vs, color="#9AA5B4", ls=":", lw=2, label="ideal: $d\\,V_s$")
ax.plot(dd, dd * (Vs + 2.5) - 2.5, color=GREEN, ls="--", lw=2, label="modelo nominal ($V_F=2{,}5$ V)")
ax.plot(dd, s_ * dd + c_, color=NAVY, lw=2.2, label=f"reta medida: $V_o={s_:.1f}\\,d{c_:+.2f}$")
ax.plot(d_m, vo_mm, "o", ms=9, color=NAVY, label="multímetro (capacitor)")
ax.plot(d_m, vo_adc10, "s", ms=8, color=RED, label="ADC com fator 10 (antes)")
if pat:
    ax.plot(list(pat.keys()), list(pat.values()), "^", ms=10, color=ORANGE, label="patamares do ensaio 2 (calibrado)")
ax.set_xlabel("razão cíclica $d$"); ax.set_ylabel("$V_o$ [V]"); ax.legend(loc="upper left", fontsize=12)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/curva_estatica.png"), dpi=160); plt.close(fig)

res = dict(d=d_m.tolist(), vo_multimetro=vo_mm.tolist(), pino_media=pino.tolist(),
           cal_ganho=float(cal_g), cal_offset=float(cal_o),
           cal_resid=(vo_mm - (cal_g * pino + cal_o)).tolist(),
           reta_inclinacao=float(s_), reta_intercepto=float(c_),
           VF=float(VF_m), r_serie=float(r_m), k=float(k_m), patamares_ensaio2=pat)
json.dump(res, open(os.path.join(HERE, "calibracao.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
