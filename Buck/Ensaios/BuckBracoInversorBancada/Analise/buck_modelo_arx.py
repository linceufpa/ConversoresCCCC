"""
Ensaio SIMULADO: modelo medio + identificacao ARX e OE (funcoes em buck_lib.py).
Se existir Analise/prbs_buck_d30.csv (t_s,duty,vo_V) usa esses dados.
Uso:  python3 -I Analise/buck_modelo_arx.py   (a partir da pasta EnsaiosBuck)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

# ------------------------------------------------------------- dados
csv = os.path.join(HERE, "prbs_buck_d30.csv")
if os.path.exists(csv):
    dat = np.loadtxt(csv, delimiter=",", skiprows=1); u_raw, y_raw = dat[:, 1], dat[:, 2]
    origem = "REAIS (prbs_buck_d30.csv)"
else:
    u_raw = prbs(N); y_raw, iLmin, frac_dcm = simula(u_raw)
    origem = "SIMULADOS"
    np.savetxt(os.path.join(HERE, "dados_simulados_prbs_buck_d30.csv"),
               np.c_[np.arange(N) * Ts, u_raw, y_raw], delimiter=",",
               header="t_s,duty,vo_V", comments="", fmt=["%.6f", "%.4f", "%.5f"])
u = u_raw - u_raw.mean(); y = y_raw - y_raw.mean()
Nid = 1000
ui, yi, uv, yv = u[:Nid], y[:Nid], u[Nid:], y[Nid:]

# ---------------------------------------------- selecao de estrutura
# Simulacao livre (so a entrada) no registro todo; fit medido em id / validacao.
tab = []
for na, nb, nk in [(2, 2, 1), (2, 2, 2), (2, 3, 2), (3, 3, 1), (3, 3, 2), (3, 4, 2), (3, 3, 3)]:
    a_, b_ = arx_fit(ui, yi, na, nb, nk)
    ys = arx_sim(a_, b_, nk, u)
    tab.append(dict(na=na, nb=nb, nk=nk, fit_id=fit_pct(yi, ys[:Nid]),
                    fit_val=fit_pct(yv, ys[Nid:])))
na, nb, nk = 3, 3, 2
a, b = arx_fit(ui, yi, na, nb, nk)
yh_v = arx_sim(a, b, nk, u)[Nid:]
polos_arx = np.roots(np.r_[1, a])
nm, dm = modelo_discreto()
polos_mod = np.roots(dm)
g_arx = b.sum() / (1 + a.sum()); g_mod = nm.sum() / dm.sum()
# modelo medio (parametros nominais), atraso z^-1 do CMPA em sombra
ym_full = signal.dlsim(signal.dlti(nm, dm, dt=Ts), u)[1].ravel()
y_mod = np.r_[0, ym_full[:-1]][Nid:]
fit_modelo = fit_pct(yv, y_mod)

# ---- OE com a mesma estrutura (nb=3, nf=3, nk=2)
f_oe, b_oe = oe_fit(ui, yi, 3, 3, 2)
yoe_v = oe_sim(f_oe, b_oe, 2, u)[Nid:]
fit_oe = fit_pct(yv, yoe_v)
polos_oe = np.roots(np.r_[1, f_oe]); g_oe = b_oe.sum() / (1 + f_oe.sum())
# ARX: predicao 1 passo (o que o MQ minimiza) x simulacao livre (o que o controle precisa)
fit_arx_pred1 = fit_pct(yv, arx_pred1(a, b, nk, u, y)[Nid:])
fit_oe_id = fit_pct(yi, oe_sim(f_oe, b_oe, 2, u)[:Nid])
# amplificacao do ruido de saida no erro de equacao do ARX: |A(e^{jw})| em w = pi
A_pi = abs(np.polyval(np.r_[1, a][::-1], -1.0))

# ---- (so simulado) varredura da amplitude do PRBS e caso sem DCM
varr, sem_dcm = [], None
if not os.path.exists(csv):
    def arx_full(uu, yy):
        uu = uu - uu.mean(); yy = yy - yy.mean()
        a_, b_ = arx_fit(uu[:Nid], yy[:Nid], 3, 3, 2)
        return fit_pct(yy[Nid:], arx_sim(a_, b_, 2, uu)[Nid:]), b_.sum() / (1 + a_.sum()), uu, yy
    for am in (0.01, 0.02, 0.03, 0.05):
        ua = prbs(N, am); ya, _, fd = simula(ua)
        fa, ga, uc, yc = arx_full(ua, ya)
        ymf = signal.dlsim(signal.dlti(nm, dm, dt=Ts), uc)[1].ravel()
        fm = fit_pct(yc[Nid:], np.r_[0, ymf[:-1]][Nid:])
        fo_, bo_ = oe_fit(uc[:Nid], yc[:Nid], 3, 3, 2)
        fo = fit_pct(yc[Nid:], oe_sim(fo_, bo_, 2, uc)[Nid:]); go = bo_.sum() / (1 + fo_.sum())
        varr.append(dict(amp=am, dcm=100 * fd, fit_arx=fa, ganho=ga, fit_modelo=fm,
                         fit_oe=fo, ganho_oe=go))
    ua = prbs(N, 0.05); ya, _, _ = simula(ua, dcm=False)
    fa, ga, _, _ = arx_full(ua, ya)
    sem_dcm = dict(fit_arx=fa, ganho=ga)

# -------------------------------------------------------------- figuras
os.makedirs(os.path.join(ROOT, "imgs"), exist_ok=True)
t_ms = np.arange(N) * Ts * 1e3

fig, ax = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True)
ax[0].step(t_ms, u_raw, where="post", color=NAVY); ax[0].set_ylabel("razão cíclica $d$")
ax[1].plot(t_ms, y_raw, color=RED, lw=1.6); ax[1].set_ylabel("$v_o$ medida [V]")
ax[1].set_xlabel("tempo [ms]")
for a_ in ax: a_.axvline(Nid * Ts * 1e3, color="#6C757D", ls=":", lw=1.4)
ax[0].text(Nid * Ts * 1e3 - 1, ax[0].get_ylim()[1], "identificação", ha="right", va="top", color="#6C757D", fontsize=12)
ax[0].text(Nid * Ts * 1e3 + 1, ax[0].get_ylim()[1], "validação", ha="left", va="top", color="#6C757D", fontsize=12)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/dados_prbs.png"), dpi=160); plt.close(fig)

tv = (np.arange(Nid, N)) * Ts * 1e3
fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(tv, yv + y_raw.mean(), color="#9AA5B4", lw=1.6, label="medido")
ax.plot(tv, yh_v + y_raw.mean(), color=RED, lw=2.0, label=f"ARX {na}-{nb}-{nk}  (ajuste {fit_pct(yv, yh_v):.1f} %)")
ax.plot(tv, y_mod + y_raw.mean(), color=GREEN, lw=1.8, ls="--", label=f"modelo médio (ajuste {fit_modelo:.1f} %)")
ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]"); ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/validacao_arx.png"), dpi=160); plt.close(fig)

# Bode: planta (sem sensor), planta+sensor, ARX
f = np.logspace(1.5, np.log10(0.45 * Fs), 600); w = 2 * np.pi * f
_, Hp = signal.freqs(num_p, den_p, w)
_, Hm = signal.freqs(num_m, den_m, w)
z_ = np.exp(1j * w * Ts)
Harx = (np.polyval(np.r_[b, np.zeros(1)][::-1][::-1], 1) if False else None)
bz = np.zeros(nk + nb); bz[nk:] = b            # b(z^-1) com atraso nk
Harx = np.polyval(bz[::-1], 1 / z_) / np.polyval(np.r_[1, a][::-1], 1 / z_)
fig, ax = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
ax[0].semilogx(f, 20 * np.log10(abs(Hp)), color="#9AA5B4", ls="--", label="$G_{vd}$ (planta)")
Hz_ = np.polyval(nm, z_) / np.polyval(dm, z_) / z_      # modelo medio discreto: ZOH + 1 amostra
ax[0].semilogx(f, 20 * np.log10(abs(Hz_)), color=GREEN, label="modelo médio × sensor (discreto)")
ax[0].semilogx(f, 20 * np.log10(abs(Harx)), color=RED, ls=":", lw=2.6, label="ARX identificado")
ax[0].set_ylabel("módulo [dB]"); ax[0].legend(loc="lower left")
ph = lambda H: np.unwrap(np.angle(H)) * 180 / np.pi
ax[1].semilogx(f, ph(Hp), color="#9AA5B4", ls="--")
ax[1].semilogx(f, ph(Hz_), color=GREEN)
ax[1].semilogx(f, ph(Harx), color=RED, ls=":", lw=2.6)
ax[1].set_ylabel("fase [°]"); ax[1].set_xlabel("frequência [Hz]")
for a_ in ax: a_.axvline(w0 / 2 / np.pi, color="#C5CCD6", lw=1.2)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/bode.png"), dpi=160); plt.close(fig)

# degrau do modelo medio (nao linear x linear), +10% em d
fig, ax = plt.subplots(figsize=(11, 4.4))
tt = np.linspace(0, 4e-3, 800)
for dd, c in ((0.05, NAVY), (-0.05, RED)):
    _, yy = signal.step((num_p, den_p), T=tt)[0:2]
    ax.plot(tt * 1e3, Vo0 + dd * yy, color=c, label=f"$\\Delta d={dd:+.2f}$")
ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]"); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/degrau_modelo.png"), dpi=160); plt.close(fig)

# ---- figuras ARX x OE
fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(tv, yv + y_raw.mean(), color="#9AA5B4", lw=1.6, label="medido")
ax.plot(tv, yh_v + y_raw.mean(), color=RED, lw=1.8, ls=":", label=f"ARX 3-3-2 ({fit_pct(yv, yh_v):.1f} %)")
ax.plot(tv, yoe_v + y_raw.mean(), color=NAVY, lw=2.0, label=f"OE 3-3-2 ({fit_oe:.1f} %)")
ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/validacao_oe.png"), dpi=160); plt.close(fig)

# predicao 1 passo x simulacao (ARX), trecho curto
yp1 = arx_pred1(a, b, nk, u, y)[Nid:]
sl = slice(0, 200)
fig, ax = plt.subplots(figsize=(11, 4.4))
ax.plot(tv[sl], yv[sl] + y_raw.mean(), color="#9AA5B4", lw=2.4, label="medido")
ax.plot(tv[sl], yp1[sl] + y_raw.mean(), color=GREEN, lw=1.6, ls="--", label=f"ARX: predição 1 passo ({fit_arx_pred1:.1f} %)")
ax.plot(tv[sl], yh_v[sl] + y_raw.mean(), color=RED, lw=1.8, label=f"ARX: simulação livre ({fit_pct(yv, yh_v):.1f} %)")
ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/pred_vs_sim.png"), dpi=160); plt.close(fig)

Hoe = np.polyval(np.r_[np.zeros(2), b_oe][::-1], 1 / z_) / np.polyval(np.r_[1, f_oe][::-1], 1 / z_)
fig, ax = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
ax[0].semilogx(f, 20 * np.log10(abs(Hz_)), color=GREEN, label="modelo médio × sensor")
ax[0].semilogx(f, 20 * np.log10(abs(Harx)), color=RED, ls=":", lw=2.6, label="ARX 3-3-2")
ax[0].semilogx(f, 20 * np.log10(abs(Hoe)), color=NAVY, ls="--", lw=2.2, label="OE 3-3-2")
ax[0].set_ylabel("módulo [dB]"); ax[0].legend(loc="lower left")
ax[1].semilogx(f, ph(Hz_), color=GREEN); ax[1].semilogx(f, ph(Harx), color=RED, ls=":", lw=2.6)
ax[1].semilogx(f, ph(Hoe), color=NAVY, ls="--", lw=2.2)
ax[1].set_ylabel("fase [°]"); ax[1].set_xlabel("frequência [Hz]")
for a_ in ax: a_.axvline(w0 / 2 / np.pi, color="#C5CCD6", lw=1.2)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/bode_oe.png"), dpi=160); plt.close(fig)

res = dict(origem=origem, w0=w0, f0_hz=w0 / 2 / np.pi, zeta=zeta, Vo0=Vo0, IL0=IL0, Kdc=Kdc,
           dIL=dIL, Lcrit=Lcrit, tau_us=tau * 1e6, f_sensor=1 / (2 * np.pi * tau),
           dVo=dIL / (8 * Fs * C), fator=FATOR, pin0=Vo0 / FATOR,
           tabela=tab, a=a.tolist(), b=b.tolist(), nk=nk,
           polos_arx=[[p.real, p.imag] for p in polos_arx],
           polos_mod=[[p.real, p.imag] for p in polos_mod],
           polos_arx_s=[[p.real, p.imag] for p in np.log(polos_arx.astype(complex)) / Ts],
           ganho_arx=float(g_arx), ganho_mod=float(g_mod),
           f_oe=f_oe.tolist(), b_oe=b_oe.tolist(), fit_oe=float(fit_oe), fit_oe_id=float(fit_oe_id),
           ganho_oe=float(g_oe), polos_oe_s=[[p.real, p.imag] for p in np.log(polos_oe.astype(complex)) / Ts],
           fit_arx_pred1=float(fit_arx_pred1), A_pi=float(A_pi),
           fit_arx=float(fit_pct(yv, yh_v)), fit_modelo=float(fit_modelo),
           modelo_num=nm.tolist(), modelo_den=dm.tolist(),
           varredura=varr, sem_dcm=sem_dcm,
           iLmin=None if os.path.exists(csv) else float(iLmin),
           frac_dcm=None if os.path.exists(csv) else float(frac_dcm))
json.dump(res, open(os.path.join(HERE, "resultados.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("modelo_num", "modelo_den")}, indent=1))
