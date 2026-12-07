"""
Figuras e numeros para o relatorio tecnico (Relatorio_Identificacao_Controle.qmd):
mapas de polos e zeros, Nyquist, sensibilidades, espaco de projeto do PI e
respostas temporais. Usa os resultados ja calculados (JSON) e o projeto
(projeto_controle.py).

Uso:  python3 -I Analise/relatorio_figuras.py
Saidas: imgs/rel_*.png, Analise/relatorio_valores.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
r2 = json.load(open(os.path.join(HERE, "resultados_real_Testeident_02.json")))
A0, B0 = pc.A0, pc.B0                         # OE: A = [1 f1 f2 f3], B = [0 0 b0 b1 b2]
Aarx = np.r_[1.0, r2["arx"]["a"]]; Barx = np.r_[0.0, 0.0, r2["arx"]["b"]]
S_pi, R_pi = pc.S_pi, pc.R_pi; S_rst, R_rst, T_rst = pc.S_rst, pc.R_rst, pc.T_rst
Ts_ = Ts
val = {}

def zp(Bq, Aq):
    """zeros e polos em z de B(q^-1)/A(q^-1) (coeficientes em potencias de q^-1)."""
    nb = np.trim_zeros(np.asarray(Bq, float), "f")
    return np.roots(nb), np.roots(np.asarray(Aq, float))

def s_eq(p): return np.log(p.astype(complex)) / Ts_
def desc(p):
    s = s_eq(np.array([p]))[0]; w = abs(s)
    return dict(z=[float(p.real), float(p.imag)], s=[float(s.real), float(s.imag)],
                f_hz=float(w / 2 / np.pi), zeta=float(-s.real / w) if w > 0 else None)

# ---------------------------------------------------------------- planta: polos e zeros
z_oe, p_oe = zp(B0, A0); z_arx, p_arx = zp(Barx, Aarx)
val["oe"] = dict(polos=[desc(p) for p in p_oe], zeros=[desc(z) for z in z_oe],
                 ganho=float(np.sum(B0) / np.sum(A0)), A=A0.tolist(), B=B0.tolist())
val["arx"] = dict(polos=[desc(p) for p in p_arx], zeros=[desc(z) for z in z_arx],
                  ganho=float(np.sum(Barx) / np.sum(Aarx)), A=Aarx.tolist(), B=Barx.tolist())
na_ = pc.plantas["Médio atualizado (físico)"]
z_ma, p_ma = zp(na_["B"], na_["A"])

def eixo_z(ax, lim=1.1):
    th = np.linspace(0, 2 * np.pi, 400); ax.plot(np.cos(th), np.sin(th), color="#C5CCD6", lw=1)
    ax.axhline(0, color="#E3E7EE", lw=0.8); ax.axvline(0, color="#E3E7EE", lw=0.8)
    ax.set_aspect("equal"); ax.set_xlabel("Re $z$"); ax.set_ylabel("Im $z$")

fig, ax = plt.subplots(1, 2, figsize=(11, 5.2))
for a_, (zz, pp, tit) in zip(ax, ((z_oe, p_oe, "OE 3-3-2"), (z_arx, p_arx, "ARX 3-3-2"))):
    eixo_z(a_)
    a_.plot(pp.real, pp.imag, "x", ms=11, mew=2.2, color=RED, label="polos")
    a_.plot(zz.real, zz.imag, "o", ms=9, mfc="none", mew=1.8, color=NAVY, label="zeros")
    a_.plot(p_ma.real, p_ma.imag, "+", ms=11, mew=1.8, color=GREEN, label="polos do médio atualizado")
    a_.set_title(tit); a_.set_xlim(-1.1, 1.1); a_.set_ylim(-1.1, 1.1); a_.legend(fontsize=10, loc="lower left")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_pz_planta.png"), dpi=170); plt.close(fig)

# zoom perto de z = 1
fig, ax = plt.subplots(figsize=(6.2, 5.2)); eixo_z(ax)
ax.plot(p_oe.real, p_oe.imag, "x", ms=11, mew=2.2, color=RED, label="polos OE")
ax.plot(z_oe.real, z_oe.imag, "o", ms=9, mfc="none", mew=1.8, color=NAVY, label="zeros OE")
ax.plot(p_arx.real, p_arx.imag, "x", ms=9, mew=1.6, color=ORANGE, label="polos ARX")
ax.plot(z_arx.real, z_arx.imag, "o", ms=7, mfc="none", mew=1.4, color=ORANGE, label="zeros ARX")
ax.plot(p_ma.real, p_ma.imag, "+", ms=11, mew=1.8, color=GREEN, label="polos médio atualizado")
ax.set_xlim(0.55, 1.02); ax.set_ylim(-0.4, 0.4); ax.legend(fontsize=9, loc="lower left"); ax.set_title("detalhe perto de $z=1$")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_pz_planta_zoom.png"), dpi=170); plt.close(fig)

# ---------------------------------------------------------------- malha fechada: polos e zeros
def mf(S_, R_, T_):
    P = pc.padd(np.convolve(A0, S_), np.convolve(B0, R_))
    Tpoly = np.atleast_1d(T_)
    num = np.convolve(B0, Tpoly)                    # y/r = T q^-2 B / P
    return P, num
mf_dados = {}
for nome, (S_, R_, T_) in (("PI", (S_pi, R_pi, R_pi)), ("RST", (S_rst, R_rst, T_rst))):
    P, num = mf(S_, R_, T_)
    zz, pp = zp(num, P)
    mf_dados[nome] = (zz, pp)
    val[f"mf_{nome}"] = dict(polos=[desc(p) for p in pp], zeros=[desc(z) for z in zz],
                            raio_max=float(np.max(abs(pp))), P=P.tolist())
fig, ax = plt.subplots(1, 2, figsize=(11, 5.2))
for a_, nome in zip(ax, ("PI", "RST")):
    zz, pp = mf_dados[nome]; eixo_z(a_)
    a_.plot(pp.real, pp.imag, "x", ms=11, mew=2.2, color=RED, label="polos de malha fechada")
    a_.plot(zz.real, zz.imag, "o", ms=9, mfc="none", mew=1.8, color=NAVY, label="zeros de $y/r$")
    a_.plot(p_oe.real, p_oe.imag, "+", ms=11, mew=1.6, color=GREEN, label="polos da planta")
    a_.set_title(f"{nome}: malha fechada $y/r$"); a_.set_xlim(-1.1, 1.1); a_.set_ylim(-1.1, 1.1)
    a_.legend(fontsize=9, loc="lower left")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_pz_mf.png"), dpi=170); plt.close(fig)

# ---------------------------------------------------------------- Nyquist e sensibilidades
W = pc.W; pz = pc.pz; f_hz = W / (2 * np.pi * Ts_)
fig, ax = plt.subplots(figsize=(6.4, 6.0))
th = np.linspace(0, 2 * np.pi, 400)
for nome, (S_, R_), c in (("PI", (S_pi, R_pi), ORANGE), ("RST", (S_rst, R_rst), NAVY)):
    Lw = pz(B0) * pz(R_) / (pz(A0) * pz(S_))
    m = np.abs(Lw) < 6
    ax.plot(Lw.real[m], Lw.imag[m], color=c, lw=2, label=nome)
    ax.plot(Lw.real[m], -Lw.imag[m], color=c, lw=1, ls=":")
ax.plot(-1, 0, "+", color=RED, ms=14, mew=2)
ax.plot(-1 + 0.5 * np.cos(th), 0.5 * np.sin(th), color=RED, ls="--", lw=1.2, label="margem de módulo 0,5")
ax.set_xlim(-2.2, 1.2); ax.set_ylim(-2.0, 1.4); ax.set_aspect("equal")
ax.set_xlabel("Re $L$"); ax.set_ylabel("Im $L$"); ax.legend(fontsize=10, loc="lower right"); ax.set_title("Nyquist de $L(e^{j\\omega})$")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_nyquist.png"), dpi=170); plt.close(fig)

fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
for nome, (S_, R_), c in (("PI", (S_pi, R_pi), ORANGE), ("RST", (S_rst, R_rst), NAVY)):
    P = pz(A0) * pz(S_) + pz(B0) * pz(R_)
    Syp = pz(A0) * pz(S_) / P; Sup = -pz(A0) * pz(R_) / P
    ax[0].semilogx(f_hz, 20 * np.log10(abs(Syp)), color=c, lw=2, label=nome)
    ax[1].semilogx(f_hz, 20 * np.log10(abs(Sup) + 1e-12), color=c, lw=2, label=nome)
    val[f"sens_{nome}"] = dict(Syp_max_dB=float(20 * np.log10(np.max(abs(Syp)))),
                              Sup_max_dB=float(20 * np.log10(np.max(abs(Sup)))),
                              Sup_nyquist_dB=float(20 * np.log10(abs(Sup[-1]) + 1e-15)))
ax[0].axhline(6.02, color=RED, ls="--", lw=1.2, label="6 dB (margem de módulo 0,5)")
ax[0].set_title("$S_{yp}=AS/P$ (perturbação $\\to$ saída)"); ax[0].set_ylabel("dB")
ax[1].set_title("$S_{up}=-AR/P$ (ruído de medição $\\to$ duty)"); ax[1].set_ylim(-80, -20)
for a_ in ax: a_.set_xlabel("frequência [Hz]"); a_.legend(fontsize=10); a_.set_xlim(20, 1e4)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_sensibilidades.png"), dpi=170); plt.close(fig)

# ---------------------------------------------------------------- espaco de projeto do PI
kps = np.linspace(0.0, 0.03, 61); kis = np.logspace(-4, -1.3, 120)
MMm = np.full((len(kis), len(kps)), np.nan); PMm = MMm.copy(); GMm = MMm.copy()
for i, ki in enumerate(kis):
    for j, kp in enumerate(kps):
        S_, R_ = pc.pi_SR(kp, ki)
        if not pc.estavel(A0, B0, S_, R_)[0]: continue
        m = pc.margens(A0, B0, S_, R_); MMm[i, j] = m["MM"]; PMm[i, j] = m["MF"]; GMm[i, j] = m["MG"]
fig, ax = plt.subplots(figsize=(8.6, 5.6))
cs = ax.contourf(kps, kis / Ts_, MMm, levels=np.linspace(0, 1, 11), cmap="Blues")
fig.colorbar(cs, ax=ax, label="margem de módulo")
ax.contour(kps, kis / Ts_, MMm, levels=[0.5], colors=[RED], linewidths=2)
ax.contour(kps, kis / Ts_, PMm, levels=[60], colors=[ORANGE], linewidths=2, linestyles="--")
ax.contour(kps, kis / Ts_, GMm, levels=[10], colors=[GREEN], linewidths=2, linestyles=":")
ax.plot(pc.Kp, pc.KiTs / Ts_, "*", ms=18, color="#222", label=f"escolhido: $K_p$={pc.Kp:.4f}, $K_i$={pc.KiTs / Ts_:.0f}")
ax.plot([], [], color=RED, lw=2, label="MM = 0,5"); ax.plot([], [], color=ORANGE, ls="--", lw=2, label="MF = 60°")
ax.plot([], [], color=GREEN, ls=":", lw=2, label="MG = 10 dB")
ax.set_yscale("log"); ax.set_xlabel("$K_p$"); ax.set_ylabel("$K_i$ [s$^{-1}$]"); ax.legend(fontsize=9, loc="upper right")
ax.set_title("Espaço de projeto do PI (região branca: instável)")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_pi_espaco.png"), dpi=170); plt.close(fig)

# ---------------------------------------------------------------- resposta ao degrau e esforco
y0, u0 = pc.y0, pc.u0
r = np.full(400, y0); r[50:] = y0 + 0.5
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
t_ = (np.arange(400) - 50) * Ts_ * 1e3
for nome, (S_, R_, T_), c in (("PI", (S_pi, R_pi, R_pi), ORANGE), ("RST", (S_rst, R_rst, T_rst), NAVY)):
    y_, u_ = pc.sim_mf(A0, B0, S_, R_, T_, r, quant=False)
    ax[0].plot(t_, y_, color=c, lw=2, label=nome); ax[1].plot(t_, u_, color=c, lw=2, label=nome)
# perturbacao de saida (degrau de -0,3 V na saida, referencia constante)
ax[0].step(t_, r, where="post", color=RED, ls="--", lw=1.2, label="referência")
for a_ in ax: a_.set_xlim(-1, 6); a_.set_xlabel("tempo [ms]"); a_.legend(fontsize=10)
ax[0].set_ylabel("$v_o$ [V]"); ax[1].set_ylabel("duty $d$")
ax[0].set_title("seguimento de referência (+0,5 V)"); ax[1].set_title("esforço de controle")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_degrau_sim.png"), dpi=170); plt.close(fig)

def sim_pert(S_, R_, T_, n=400, k0=50, dv=-0.3):
    """referencia constante; degrau de perturbacao dv somado a saida em k0."""
    y = np.full(n, y0); yd = np.zeros(n); u = np.full(n, u0)
    for k in range(n):
        acc = 0.0
        for i in range(1, len(A0)):
            if k - i >= 0: acc -= A0[i] * yd[k - i]
        for i in range(len(B0)):
            if k - i >= 0: acc += B0[i] * (u[k - i] - u0)
        yd[k] = acc; y[k] = y0 + yd[k] + (dv if k >= k0 else 0.0)
        v = float(np.sum(np.atleast_1d(T_))) * y0 if np.ndim(T_) == 0 else np.sum(T_) * y0
        for i in range(len(R_)): v -= R_[i] * (y[k - i] if k - i >= 0 else y0)
        for i in range(1, len(S_)): v -= S_[i] * (u[k - i] if k - i >= 0 else u0)
        u[k] = min(max(v / S_[0], pc.UMIN), pc.UMAX)
    return y, u
fig, ax = plt.subplots(figsize=(8.6, 4.2))
for nome, (S_, R_, T_), c in (("PI", (S_pi, R_pi, R_pi), ORANGE), ("RST", (S_rst, R_rst, T_rst), NAVY)):
    y_, _ = sim_pert(S_, R_, T_); ax.plot(t_, y_, color=c, lw=2, label=nome)
ax.axhline(y0, color=RED, ls="--", lw=1.2); ax.set_xlim(-1, 6)
ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ [V]"); ax.legend(fontsize=10)
ax.set_title("rejeição de perturbação: degrau de −0,3 V na saída")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/rel_perturbacao.png"), dpi=170); plt.close(fig)

# ---------------------------------------------------------------- resumo numerico
val["PI"] = dict(Kp=float(pc.Kp), Ki=float(pc.KiTs / Ts_), q0=float(R_pi[0]), q1=float(R_pi[1]),
                 margens={k: (float(v) if v is not None else None) for k, v in pc.m_pi.items() if k != "wc"})
val["RST"] = dict(R=R_rst.tolist(), S=S_rst.tolist(), T=float(T_rst),
                  margens={k: (float(v) if v is not None else None) for k, v in pc.m_rst.items() if k != "wc"},
                  cond=pc.esc["cond"], residuo=pc.esc["res"])
json.dump(val, open(os.path.join(HERE, "relatorio_valores.json"), "w"), indent=1)

fmt = lambda d: "z=%.4f%+.4fj  s=%.0f%+.0fj  f=%.0f Hz zeta=%s" % (d["z"][0], d["z"][1], d["s"][0], d["s"][1], d["f_hz"], ("%.3f" % d["zeta"]) if d["zeta"] is not None else "-")
for k in ("oe", "arx", "mf_PI", "mf_RST"):
    print("==", k, "ganho=%.3f" % val[k]["ganho"] if "ganho" in val[k] else "")
    for d in val[k]["polos"]: print("  polo ", fmt(d))
    for d in val[k]["zeros"]: print("  zero ", fmt(d))
print({k: val[k] for k in ("sens_PI", "sens_RST")})
