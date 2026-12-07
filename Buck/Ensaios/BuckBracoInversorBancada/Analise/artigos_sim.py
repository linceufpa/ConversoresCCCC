"""
Estudos de apoio aos drafts de artigo (~/GitRTx/Artigos2027/BUCK2-LPV-RST e BUCK3-SPC-RST).

 A3) SPC (DeePC sem restricoes) -> RST a partir dos DADOS REAIS (Testeident_02, 1000 amostras de
     identificacao, desvios em torno da media), varredura em lambda; avaliado sobre o OE e o ARX
     identificados, com T = R(1) imposto.
 A2) Planta substituta LPV: hipotese H5 do relatorio de discrepancia (no de chaveamento filtrado +
     v_o filtrado, L e C nominais, FIT 91 %) linearizada e parametrizada por R e Vs.
     Quatro controladores (PI, RST fixo, RST + normalizacao por Vs, LPV-RST por cancelamento),
     margem de modulo congelada em grade (R, Vs) e simulacao media nao linear com degraus de
     referencia, de carga e de Vs.

Uso:  python3 -I Analise/artigos_sim.py
Saidas: imgs/art_*.png, Analise/artigos_sim.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
A0, B0, Hs, Hr = pc.A0, pc.B0, pc.Hs, pc.Hr
r2 = json.load(open(os.path.join(HERE, "resultados_real_Testeident_02.json")))
ARX = pc.plantas["ARX ensaio 2"]
out = {}
img = lambda n: os.path.join(ROOT, "imgs", n)

# ======================================================================== A3) SPC com dados reais
v = np.loadtxt(os.path.join(ROOT, "dados", "Testeident_02.csv"), skiprows=1)
u_raw, y_raw = v[1500:3000], v[3000:]
u = (u_raw - u_raw.mean())[:1000]; y = (y_raw - y_raw.mean())[:1000]

def spc_rst(u, y, p=6, f=25, lam=1e3):
    du = np.r_[0.0, np.diff(u)]
    N = len(u); cols = range(p, N - f)
    Wp = np.array([np.r_[du[k - p:k], y[k - p + 1:k + 1]] for k in cols]).T
    Uf = np.array([du[k:k + f] for k in cols]).T
    Yf = np.array([y[k + 1:k + f + 1] for k in cols]).T
    Lz = Yf @ np.linalg.pinv(np.vstack([Wp, Uf]))
    Lw, Lu = Lz[:, :2 * p], Lz[:, 2 * p:]
    K = np.linalg.solve(Lu.T @ Lu + lam * np.eye(f), Lu.T)
    kr = K[0] @ np.ones(f); kw = K[0] @ Lw
    Sp = np.r_[1.0, kw[:p][::-1]]; R = kw[p:][::-1]
    lam_n = lam / (np.trace(Lu.T @ Lu) / f)
    return np.convolve(Hs, Sp), R, float(kr), float(lam_n)

y0, u0 = pc.y0, pc.u0
r_ = np.full(400, y0); r_[50:] = y0 + 0.5; t_ = (np.arange(400) - 50) * Ts * 1e3
def resposta(A, B, S, R, T):
    ys, us = pc.sim_mf(A, B, S, R, T, r_, quant=False)
    rel = (ys[50:] - y0) / 0.5; fora = np.flatnonzero(abs(rel - 1) > 0.05)
    return ys, us, dict(acomod_ms=float((fora[-1] + 1) * Ts * 1e3) if len(fora) else 0.0,
                        sobressinal=float(100 * max(0, rel.max() - 1)), erro_final_pct=float(100 * (rel[-1] - 1)))

lams = [1e2, 3e2, 1e3, 3e3, 1e4, 3e4, 1e5]
spc = []
for p in (4, 6, 8):
    for lam in lams:
        S_, R_, kr, lam_n = spc_rst(u, y, p=p, lam=lam)
        T_ = float(np.sum(R_))
        reg = dict(p=p, lam=lam, lam_n=lam_n, kr=kr, R1=T_, kr_vs_R1_pct=100 * (kr / T_ - 1), nS=len(S_) - 1, nR=len(R_) - 1)
        for nome, (A_, B_) in (("OE", (A0, B0)), ("ARX", (ARX["A"], ARX["B"]))):
            ok, raio = pc.estavel(A_, B_, S_, R_)
            reg[nome] = dict(estavel=ok, raio=raio)
            if ok:
                m = pc.margens(A_, B_, S_, R_)
                reg[nome].update(MM=m["MM"], atraso_Ts=m["atraso_Ts"], fc_Hz=m["fc_Hz"])
                reg[nome].update(resposta(A_, B_, S_, R_, T_)[2])
                reg[nome]["erro_final_sem_T_pct"] = resposta(A_, B_, S_, R_, kr)[2]["erro_final_pct"]
        spc.append(reg)
out["spc_real"] = dict(N=1000, ruido_rms=r2["ruido_rms"], casos=spc)

fig, ax = plt.subplots(1, 3, figsize=(14, 4.2))
yo, uo, _ = resposta(A0, B0, pc.S_rst, pc.R_rst, pc.T_rst)
ax[0].plot(t_, yo, color=NAVY, lw=2.4, label="model-based RST (OE)")
ax[1].plot(t_, uo, color=NAVY, lw=2.4)
cores = {1e3: ORANGE, 1e4: GREEN, 1e5: "#7B4FD0"}
for lam, cor in cores.items():
    S_, R_, kr, lam_n = spc_rst(u, y, p=6, lam=lam); T_ = float(np.sum(R_))
    if pc.estavel(A0, B0, S_, R_)[0]:
        ys, us, _ = resposta(A0, B0, S_, R_, T_)
        ax[0].plot(t_, ys, color=cor, lw=1.8, ls="--", label=f"SPC-RST, $\\bar\\lambda$={lam_n:.2g}")
        ax[1].plot(t_, us, color=cor, lw=1.6, ls="--")
ax[0].step(t_, r_, where="post", color=RED, ls=":", lw=1.2, label="reference")
for a_ in ax[:2]: a_.set_xlim(-0.5, 5); a_.set_xlabel("time [ms]")
ax[0].set_ylabel("$v_o$ [V]"); ax[1].set_ylabel("duty"); ax[0].legend(fontsize=8)
ax[0].set_title("SPC from bench data, on OE model"); ax[1].set_title("control effort")
for p, mk in ((4, "s"), (6, "o"), (8, "^")):
    cs = [c for c in spc if c["p"] == p]
    ax[2].semilogx([c["lam_n"] for c in cs], [c["OE"].get("MM", np.nan) for c in cs], mk + "-", color=NAVY, label=f"$\\Delta M$ (OE), p={p}")
    ax[2].semilogx([c["lam_n"] for c in cs], [c["ARX"].get("MM", np.nan) for c in cs], mk + ":", color=ORANGE, label=f"$\\Delta M$ (ARX), p={p}")
ax[2].axhline(pc.m_rst["MM"], color="#9AA5B4", ls="--", lw=1); ax[2].set_xlabel("normalized $\\bar\\lambda$")
ax[2].set_ylabel("modulus margin"); ax[2].set_title("robustness vs. regularization"); ax[2].legend(fontsize=7)
fig.tight_layout(); fig.savefig(img("art_spc_real.png"), dpi=170); plt.close(fig)

# ======================================================================== A2) planta substituta LPV (H5)
disc = json.load(open(os.path.join(HERE, "discrepancia.json")))
h5 = disc["hipoteses"]["H5"]["par"]
L_, C_, rr = h5["L"], h5["C"], h5["r"]; w1, w2, t1, t2 = h5["w1"], h5["w2"], h5["tau1"], h5["tau2"]
VF_ = 2.44; Vs0, R0 = 30.0, 10.0; d0 = 0.30

def ss_cont(Rl, Vs_):
    """x = [iL, vC, f1, f2]; entrada d; afim: termo constante -VF no no de chaveamento."""
    A = np.array([[-rr / L_, -1 / L_, 0, 0],
                  [1 / C_, -1 / (Rl * C_), 0, 0],
                  [0, 0, -1 / t1, 0],
                  [0, 1 / t2, 0, -1 / t2]])
    Bd = np.array([(Vs_ + VF_) / L_, 0, (Vs_ + VF_) / t1, 0])
    Bc = np.array([-VF_ / L_, 0, -VF_ / t1, 0])
    Cy = np.array([0, 0, w1, w2])
    return A, Bd, Bc, Cy

def planta_sub(Rl, Vs_):
    A, Bd, _, Cy = ss_cont(Rl, Vs_)
    n_, d_ = signal.ss2tf(A, Bd[:, None], Cy[None, :], np.zeros((1, 1)))
    n_, d_, _ = signal.cont2discrete((np.atleast_1d(n_.squeeze()), d_), Ts, "zoh")
    n_ = np.atleast_1d(n_.squeeze())           # n_[0] = 0 (ZOH: 1 amostra) ; +1 amostra do CMPA
    return np.asarray(d_, float), np.r_[0.0, n_]

def ccm_ok(Rl, Vs_, d=d0):
    vo = Rl / (Rl + rr) * (d * (Vs_ + VF_) - VF_); il = vo / Rl
    dil = (Vs_ - vo - rr * il) * d * Ts / L_
    return il - dil / 2, il, dil
R_ccm = [Rl for Rl in np.linspace(3, 30, 541) if ccm_ok(Rl, Vs0)[0] > 0][-1]

# validacao da substituta linear em R = 10 contra o ensaio (desvios)
Asub0, Bsub0 = planta_sub(R0, Vs0)
yv_sub = lfilter(Bsub0, Asub0, u_raw - u_raw.mean()); yv_sub -= yv_sub.mean()
fit_sub = float(fit_pct((y_raw - y_raw.mean())[1000:], yv_sub[1000:]))
g_sub = float(np.sum(Bsub0) / np.sum(Asub0))

def polos_info(A):
    z = np.roots(A); s = np.log(z.astype(complex)) / Ts
    return [dict(f_hz=float(abs(si) / 2 / np.pi), zeta=float(-si.real / abs(si))) for si in s if si.imag >= 0]

# projeto RST por cancelamento: P = P2 A ; reduzida: Hs S' + r0 B Hr = P2
Pd = pc.polo2(700, 1.0 - 1e-9)
def rst_cancel(A, B):
    Bh = np.convolve(B, Hr); nB = len(Bh) - 1
    P2 = Pd.copy()
    while len(P2) - 1 < nB: P2 = np.convolve(P2, [1, -0.4])
    M = np.zeros((nB + 1, nB + 1))
    for j in range(nB): M[j:j + 2, j] = Hs
    M[:, nB] = Bh
    x = np.linalg.solve(M, P2)
    S = np.convolve(Hs, x[:nB]); R = x[nB] * np.convolve(Hr, A)
    return S, R, float(np.sum(R)), float(np.linalg.cond(M))
S_fix, R_fix, T_fix, cond_red = rst_cancel(Asub0, Bsub0)
Kp, KiTs = pc.Kp, pc.KiTs
S_pi, R_pi = pc.pi_SR(Kp, KiTs)

def ctrl_em(nome, Rl, Vs_):
    """Coeficientes (S, R, T) que cada controlador usa no ponto (R, Vs); escala de entrada g_u."""
    if nome == "PI": return S_pi, R_pi, float(np.sum(R_pi)), 1.0
    if nome == "RST fixed": return S_fix, R_fix, T_fix, 1.0
    if nome == "RST + Vs norm.": return S_fix, R_fix, T_fix, (Vs0 + VF_) / (Vs_ + VF_)
    A, B = planta_sub(Rl, Vs0)                         # LPV-RST: forma em R, ganho em Vs
    S, R, T, _ = rst_cancel(A, B); return S, R, T, (Vs0 + VF_) / (Vs_ + VF_)

NOMES = ["PI", "RST fixed", "RST + Vs norm.", "LPV-RST"]
grade_R = [5, 7.5, 10, 12.5, 15]; grade_V = [24, 27, 30]
mm = {n: np.zeros((len(grade_V), len(grade_R))) for n in NOMES}
for i, Vs_ in enumerate(grade_V):
    for j, Rl in enumerate(grade_R):
        A, B = planta_sub(Rl, Vs_)
        for n in NOMES:
            S, R, T, gu = ctrl_em(n, Rl, Vs_)
            ok, _ = pc.estavel(A, B * gu, S, R)
            mm[n][i, j] = pc.margens(A, B * gu, S, R)["MM"] if ok else 0.0
lpv_tab = [dict(R=Rl, polos=polos_info(planta_sub(Rl, Vs0)[0]), ganho=float(np.sum(planta_sub(Rl, Vs0)[1]) / np.sum(planta_sub(Rl, Vs0)[0])),
                ccm_imin=float(ccm_ok(Rl, Vs0)[0])) for Rl in grade_R + [20]]

# simulacao media nao linear (por amostra, afim exata) com R(t), Vs(t)
cache = {}
def disc_af(Rl, Vs_, d):
    key = (round(Rl, 6), round(Vs_, 6))
    if key not in cache:
        A, Bd, Bc, _ = ss_cont(Rl, Vs_)
        M = np.zeros((6, 6)); M[:4, :4] = A; M[:4, 4] = Bd; M[:4, 5] = Bc
        E = expm(M * Ts); cache[key] = (E[:4, :4], E[:4, 4], E[:4, 5])
    Phi, Gd, Gc = cache[key]; return Phi, Gd * d + Gc
Cy = ss_cont(R0, Vs0)[3]

def x_eq(Rl, Vs_, d):
    A, Bd, Bc, _ = ss_cont(Rl, Vs_); return np.linalg.solve(A, -(Bd * d + Bc))
y_eq = float(Cy @ x_eq(R0, Vs0, d0))

def sim_nl(nome, n, Rt, Vt, rt, tau_R=1e-3):
    x = x_eq(Rt[0], Vt[0], d0); yh = np.full(n, y_eq); uh = np.full(n, d0); vh = np.zeros(n); y = np.zeros(n)
    Rhat = Rt[0]; a_f = np.exp(-Ts / tau_R); d_ap = d0; uprev = d0
    for k in range(n):
        y[k] = Cy @ x; vh[k] = x[1]
        Rhat = a_f * Rhat + (1 - a_f) * (x[1] / max(x[0], 1e-3))      # estimador de carga vC/iL filtrado
        S, R, T, gu = ctrl_em(nome, Rhat, Vt[k])
        # forma direta sobre a variavel normalizada u~ = u / gu (sem salto, Prop. bumpless)
        acc = T * rt[k]
        for i in range(len(R)): acc -= R[i] * (y[k - i] if k - i >= 0 else y_eq)
        for i in range(1, len(S)): acc -= S[i] * (uh[k - i] / (gu_h[k - i] if k - i >= 0 else 1.0) if k - i >= 0 else d0)
        ut = acc / S[0]; uk = min(max(ut * gu, 0.10), 0.45); uh[k] = uk; gu_h[k] = gu
        Phi, w = disc_af(Rt[k], Vt[k], d_ap); x = Phi @ x + w; d_ap = uk   # u_k aplicado no periodo seguinte
    return y, uh, vh

n = 1600; tms = np.arange(n) * Ts * 1e3
cen = {
    "reference step +0.5 V": (np.full(n, R0), np.full(n, Vs0), np.where(np.arange(n) >= 100, y_eq + 0.5, y_eq)),
    "load step 10 -> 5 ohm": (np.where(np.arange(n) >= 100, 5.0, R0), np.full(n, Vs0), np.full(n, y_eq)),
    "input step 30 -> 24 V": (np.full(n, R0), np.where(np.arange(n) >= 100, 24.0, Vs0), np.full(n, y_eq)),
}
res_t = {}
fig, ax = plt.subplots(1, 3, figsize=(14, 4.2))
cor_c = dict(zip(NOMES, [ORANGE, "#9AA5B4", GREEN, NAVY]))
for j, (cn, (Rt, Vt, rt)) in enumerate(cen.items()):
    res_t[cn] = {}
    for nm in NOMES:
        gu_h = np.ones(n)
        yy, uu, vv = sim_nl(nm, n, Rt, Vt, rt)
        e = yy - rt; kk = np.arange(n) >= 100
        fora = np.flatnonzero(abs(e[kk]) > 0.05 * 0.5 + 1e-12)
        res_t[cn][nm] = dict(ITAE=float(np.sum(np.arange(kk.sum()) * Ts * abs(e[kk])) * 1e3),
                             desvio_max=float(np.max(abs(e[kk]))), recup_ms=float((fora[-1] + 1) * Ts * 1e3) if len(fora) else 0.0)
        ax[j].plot(tms - 5, yy, color=cor_c[nm], lw=1.8, label=nm)
    ax[j].plot(tms - 5, rt, color=RED, ls=":", lw=1.2); ax[j].set_xlim(-0.5, 12); ax[j].set_title(cn)
    ax[j].set_xlabel("time [ms]")
ax[0].set_ylabel("measured output (surrogate) [V]"); ax[0].legend(fontsize=8)
fig.tight_layout(); fig.savefig(img("art_lpv_tempo.png"), dpi=170); plt.close(fig)

fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.2))
for nm in NOMES:
    ax[0].plot(grade_R, mm[nm][grade_V.index(30)], "o-", color=cor_c[nm], label=nm)
    ax[1].plot(grade_V, mm[nm][:, grade_R.index(10)], "o-", color=cor_c[nm], label=nm)
ax[0].axvline(R_ccm, color=RED, ls="--", lw=1); ax[0].text(R_ccm - 0.3, 0.05, "CCM limit", color=RED, ha="right", fontsize=9)
ax[0].set_xlabel("load $R$ [$\\Omega$] ($V_s$ = 30 V)"); ax[1].set_xlabel("$V_s$ [V] ($R$ = 10 $\\Omega$)")
for a_ in ax: a_.set_ylabel("frozen modulus margin $\\Delta M$"); a_.set_ylim(0, 0.8)
ax[0].legend(fontsize=8); fig.tight_layout(); fig.savefig(img("art_lpv_margem.png"), dpi=170); plt.close(fig)

out["lpv_sub"] = dict(par_H5=h5, fit_validacao=fit_sub, ganho_R10=g_sub, R_ccm_limite=float(R_ccm), cond_reduzido=cond_red,
                      polos_R=lpv_tab, grade_R=grade_R, grade_V=grade_V,
                      MM={k: v_.tolist() for k, v_ in mm.items()}, tempo=res_t, y_eq=y_eq,
                      PI=dict(Kp=Kp, KiTs=KiTs))
json.dump(out, open(os.path.join(HERE, "artigos_sim.json"), "w"), indent=1, default=float)

print("== A3 SPC (dados reais)")
for c in spc:
    print(f"p={c['p']} lam={c['lam']:8.0f} lam_n={c['lam_n']:.3g} kr/R1-1={c['kr_vs_R1_pct']:+6.1f}%  "
          f"OE: {c['OE'].get('MM', 'instavel') if c['OE']['estavel'] else 'instavel'}  ARX: {c['ARX'].get('MM', 'inst') if c['ARX']['estavel'] else 'instavel'}  "
          f"acomod OE={c['OE'].get('acomod_ms')} erro sem T={c['OE'].get('erro_final_sem_T_pct')}")
print("== A2 substituta: fit validacao %.1f %%, ganho %.1f, R_ccm %.1f ohm, cond %.1e" % (fit_sub, g_sub, R_ccm, cond_red))
for t in lpv_tab: print(t)
for k, v_ in mm.items(): print(k, np.round(v_, 3).tolist())
print(json.dumps(res_t, indent=1))
