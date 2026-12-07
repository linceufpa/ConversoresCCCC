"""
Ensaio REAL: identificacao ARX e OE a partir do export de memoria do CCS,
comparando com o sistema simulado (modelo medio e simulacao chaveada).

Entrada: export do CCS (Memory Browser -> Save Memory, formato float):
  1a linha  "1651 9 c000 1 1194 ..."  (cabecalho TI: float, end. 0xC000, 4500 valores)
  depois 4500 valores = DadosBuck[3][1500] em sequencia: t (1500), duty (1500), Vo (1500)

Uso:  python3 -I Analise/ident_real.py [arquivo]   (padrao: dados/Testeident.csv)
Saidas: Analise/<nome>_limpo.csv, Analise/resultados_real[_<nome>].json, imgs/real[_<nome>]_*.png
(sem sufixo para o primeiro ensaio, Testeident.csv, usado nos slides)
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

arq = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dados", "Testeident.csv")
nome = os.path.splitext(os.path.basename(arq))[0]
suf = "" if nome == "Testeident" else "_" + nome
fig_ = lambda base: os.path.join(ROOT, f"imgs/real{suf}_{base}.png")

# ------------------------------------------------------------ leitura
with open(arq) as fh:
    cab = fh.readline().split()
if cab[0] == "1651":                       # export de memoria do CCS
    v = np.loadtxt(arq, skiprows=1)
    n = len(v) // 3
    t, u_raw, y_raw = v[:n], v[n:2 * n], v[2 * n:3 * n]
else:                                      # CSV t_s,duty,vo_V
    d_ = np.loadtxt(arq, delimiter=",", skiprows=1)
    t, u_raw, y_raw = d_[:, 0], d_[:, 1], d_[:, 2]
n = len(u_raw)
np.savetxt(os.path.join(HERE, nome + "_limpo.csv"), np.c_[t, u_raw, y_raw], delimiter=",",
           header="t_s,duty,vo_V", comments="", fmt=["%.6f", "%.4f", "%.5f"])

# conferencias do ensaio
niveis = np.unique(np.round(u_raw, 4))
prbs_ok = bool(np.allclose(prbs(n, (niveis[-1] - niveis[0]) / 2), u_raw, atol=1e-4)) if len(niveis) == 2 else False
LSB_vo = VREF / NADC * FATOR
ruido = float(np.std(np.diff(y_raw, 2)) / np.sqrt(6))   # estimativa do ruido branco de medicao

u = u_raw - u_raw.mean(); y = y_raw - y_raw.mean()
Nid = 2 * n // 3
ui, yi, yv = u[:Nid], y[:Nid], y[Nid:]

# ---------------------------------------------- ARX e OE: estruturas
tab = []
for na_, nb_, nk_ in [(2, 2, 1), (2, 2, 2), (3, 3, 1), (3, 3, 2), (3, 3, 3), (4, 4, 2)]:
    a_, b_ = arx_fit(ui, yi, na_, nb_, nk_)
    fa = fit_pct(yv, arx_sim(a_, b_, nk_, u)[Nid:])
    f_, bo_ = oe_fit(ui, yi, nb_, na_, nk_)
    fo = fit_pct(yv, oe_sim(f_, bo_, nk_, u)[Nid:])
    tab.append(dict(n=f"{na_}-{nb_}-{nk_}", fit_arx=fa, fit_oe=fo,
                    ganho_arx=b_.sum() / (1 + a_.sum()), ganho_oe=bo_.sum() / (1 + f_.sum())))

a, b = arx_fit(ui, yi, 3, 3, 2)
f_oe, b_oe = oe_fit(ui, yi, 3, 3, 2)
y_arx = arx_sim(a, b, 2, u); y_oe = oe_sim(f_oe, b_oe, 2, u)
s_polos = lambda p: np.log(p.astype(complex)) / Ts

# ---------------------------------------------- sistema simulado
nm, dm = modelo_discreto()
# G(z) = z^-1 * nm(z)/dm(z); em z^-1 (lfilter): numerador [0, 0, b0, b1, b2] -> atraso total 2
nom = lambda x: lfilter(np.r_[0, 0, nm], dm, x)
y_nom = nom(u)                                                  # modelo medio (desvios)

# Modelo medio ATUALIZADO com as perdas medidas (multimetro, 25/11/2026):
#   Vo = 28,0 d - 2,11  ->  V_F = 2,44 V e r = 1,59 ohm em serie com o indutor
#   L di/dt = d Vs - (1-d) V_F - r i - v ;  C dv/dt = i - v/R ; sem o polo de 589 Hz
VF_m, r_m = 2.44, 1.59
num_a = [(Vs + VF_m) / (L * C)]; den_a = [1, r_m / L + 1 / (R * C), (1 + r_m / R) / (L * C)]
na_, da_, _ = signal.cont2discrete((num_a, den_a), Ts, "zoh")
na_ = np.trim_zeros(np.atleast_1d(na_.squeeze()), "f")
atu = lambda x: lfilter(np.r_[0, 0, na_], da_, x)
y_atu = atu(u)
y_sw, iLmin_sw, dcm_sw = simula(u_raw)                         # chaveado, mesma entrada
y_swd = y_sw - y_sw.mean()

# ---------------------------------------------- resposta ao degrau
# (a) nao parametrica: FIR por MQ (80 coeficientes) -> soma acumulada
nt = 80
Phi = np.array([u[k - np.arange(nt)] for k in range(nt, n)])
h = np.linalg.solve(Phi.T @ Phi + 1e-4 * np.eye(nt), Phi.T @ y[nt:])
DU = niveis[-1] - niveis[0] if len(niveis) == 2 else 0.04
st_fir = DU * np.cumsum(h)
kk = np.arange(nt)
st_arx = arx_sim(a, b, 2, DU * np.ones(nt))
st_oe = oe_sim(f_oe, b_oe, 2, DU * np.ones(nt))
st_nom = DU * nom(np.ones(nt))
st_atu = DU * atu(np.ones(nt))

# ---------------------------------------------- figuras
tm = np.arange(n) * Ts * 1e3
fig, ax = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True)
ax[0].step(tm, u_raw, where="post", color=NAVY); ax[0].set_ylabel("razão cíclica $d$")
ax[1].plot(tm, y_raw, color=RED, lw=1.4, label=f"medido (média {y_raw.mean():.2f} V)")
ax[1].plot(tm, y_sw, color=GREEN, lw=1.4, ls="--", label=f"simulado chaveado (média {y_sw.mean():.2f} V)")
ax[1].set_ylabel("$v_o$ [V]"); ax[1].set_xlabel("tempo [ms]")
ax[1].legend(loc="upper center", bbox_to_anchor=(0.5, 1.22), ncol=2)
fig.tight_layout(); fig.savefig(fig_("dados"), dpi=160); plt.close(fig)

tv = tm[Nid:]
fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(tv, yv + y_raw.mean(), color="#9AA5B4", lw=1.8, label="medido")
ax.plot(tv, y_arx[Nid:] + y_raw.mean(), color=RED, lw=1.6, ls=":", label=f"ARX 3-3-2 ({fit_pct(yv, y_arx[Nid:]):.1f} %)")
ax.plot(tv, y_oe[Nid:] + y_raw.mean(), color=NAVY, lw=1.8, label=f"OE 3-3-2 ({fit_pct(yv, y_oe[Nid:]):.1f} %)")
ax.plot(tv, y_nom[Nid:] + y_raw.mean(), color=GREEN, lw=1.5, ls="--", label=f"médio nominal ({fit_pct(yv, y_nom[Nid:]):.0f} %)")
ax.plot(tv, y_atu[Nid:] + y_raw.mean(), color=ORANGE, lw=1.5, ls="-.", label=f"médio atualizado ({fit_pct(yv, y_atu[Nid:]):.0f} %)")
ax.set_xlim(tv[0], tv[0] + 15); ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.2), ncol=5, fontsize=11)
fig.tight_layout(); fig.savefig(fig_("validacao"), dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(kk * Ts * 1e3, st_fir, "o", ms=4, color="#9AA5B4", label="dados (FIR, sem estrutura)")
ax.plot(kk * Ts * 1e3, st_arx, color=RED, ls=":", lw=2.4, label="ARX 3-3-2")
ax.plot(kk * Ts * 1e3, st_oe, color=NAVY, lw=2.0, label="OE 3-3-2")
ax.plot(kk * Ts * 1e3, st_nom, color=GREEN, ls="--", lw=2.0, label="modelo médio nominal")
ax.plot(kk * Ts * 1e3, st_atu, color=ORANGE, ls="-.", lw=2.0, label="médio atualizado ($V_F$, $r$ medidos)")
ax.set_xlabel("tempo após a mudança do duty [ms]"); ax.set_ylabel(f"$\\Delta v_o$ [V] (degrau $\\Delta d={DU:.2f}$)")
ax.legend(loc="lower right")
fig.tight_layout(); fig.savefig(fig_("degrau"), dpi=160); plt.close(fig)

fq = np.logspace(1.5, np.log10(0.45 * Fs), 600); z_ = np.exp(1j * 2 * np.pi * fq * Ts)
H = lambda bb, aa, nk_: np.polyval(np.r_[np.zeros(nk_), bb][::-1], 1 / z_) / np.polyval(np.r_[1, aa][::-1], 1 / z_)
Hn = np.polyval(nm, z_) / np.polyval(dm, z_) / z_
Ha = np.polyval(na_, z_) / np.polyval(da_, z_) / z_
fig, ax = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
ph = lambda X: np.unwrap(np.angle(X)) * 180 / np.pi
for X, c, ls, lb in ((Hn, GREEN, "--", "modelo médio nominal"), (Ha, ORANGE, "-.", "médio atualizado"), (H(b, a, 2), RED, ":", "ARX 3-3-2"),
                     (H(b_oe, f_oe, 2), NAVY, "-", "OE 3-3-2")):
    ax[0].semilogx(fq, 20 * np.log10(abs(X)), color=c, ls=ls, lw=2.2, label=lb)
    ax[1].semilogx(fq, ph(X), color=c, ls=ls, lw=2.2)
ax[0].set_ylabel("módulo [dB]"); ax[0].legend(loc="lower left")
ax[1].set_ylabel("fase [°]"); ax[1].set_xlabel("frequência [Hz]")
fig.tight_layout(); fig.savefig(fig_("bode"), dpi=160); plt.close(fig)

# ---------------------------------------------- resultados
c2 = lambda arr: [[float(p.real), float(p.imag)] for p in arr]
res = dict(arquivo=os.path.basename(arq), n=n, niveis_duty=niveis.tolist(), prbs_confere=prbs_ok,
           vo_medio=float(y_raw.mean()), vo_std=float(y_raw.std()),
           vo_medio_sim=float(y_sw.mean()), vo_nominal=float(Vo0), dcm_sim=float(dcm_sw),
           ruido_rms=ruido, LSB_vo=LSB_vo, Nid=Nid, tabela=tab,
           arx=dict(a=a.tolist(), b=b.tolist(), fit=fit_pct(yv, y_arx[Nid:]), ganho=float(b.sum() / (1 + a.sum())),
                    polos_s=c2(s_polos(np.roots(np.r_[1, a]))), A_pi=float(abs(np.polyval(np.r_[1, a][::-1], -1.0)))),
           oe=dict(f=f_oe.tolist(), b=b_oe.tolist(), fit=fit_pct(yv, y_oe[Nid:]), ganho=float(b_oe.sum() / (1 + f_oe.sum())),
                   polos_s=c2(s_polos(np.roots(np.r_[1, f_oe]))), zeros_z=c2(np.roots(b_oe))),
           nominal=dict(fit=fit_pct(yv, y_nom[Nid:]), ganho=float(Kdc), polos_s=c2(s_polos(np.roots(dm)))),
           chaveado=dict(fit=fit_pct(yv, y_swd[Nid:])),
           atualizado=dict(VF=VF_m, r=r_m, fit=fit_pct(yv, y_atu[Nid:]), ganho=float((Vs + VF_m) / (1 + r_m / R)),
                           polos_s=c2(np.roots(den_a))),
           degrau=dict(DU=float(DU), fir=st_fir[:16].tolist(), fir_final=float(st_fir[-1]),
                       fir_pico=float(st_fir.max()), k_pico=int(st_fir.argmax()), nominal=st_nom[:16].tolist(),
                       h0=float(h[0]), h1=float(h[1])))
json.dump(res, open(os.path.join(HERE, f"resultados_real{suf}.json"), "w"), indent=1)
print(json.dumps({k: res[k] for k in ("arquivo", "prbs_confere", "vo_medio", "vo_medio_sim", "ruido_rms", "LSB_vo")}, indent=1))
for k in ("arx", "oe", "nominal", "atualizado", "chaveado"):
    print(k, {kk_: (round(vv, 2) if isinstance(vv, float) else vv) for kk_, vv in res[k].items() if kk_ in ("fit", "ganho", "polos_s", "A_pi")})
for r_ in tab: print(r_["n"], "ARX %.1f (g %.1f) | OE %.1f (g %.1f)" % (r_["fit_arx"], r_["ganho_arx"], r_["fit_oe"], r_["ganho_oe"]))
