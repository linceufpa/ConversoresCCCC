"""
Estudos teoricos/numericos de apoio ao Plano de Publicacao (Plano_Publicacao.qmd):
 1) vies assintotico do ARX(1) com ruido de medicao (formula fechada x Monte Carlo)
 2) Bezout completo (9x9) x reduzido (6x6) e erro em float32
 3) troca de coeficientes do RST: realizacao direta x incremental x observavel (TDF2)
 4) fisica para LPV: migracao de polos com R e efeito de Vs (normalizacao)
 5) SPC (DeePC sem restricoes) -> controlador RST: obtido so de dados

Uso:  python3 -I Analise/plano_figuras.py
Saidas: imgs/plano_*.png, Analise/plano_valores.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
A0, B0, Hs, Hr = pc.A0, pc.B0, pc.Hs, pc.Hr
val = {}
rng = np.random.default_rng(7)

# ===================================================================== 1) vies ARX(1)
# x_k = -a x_{k-1} + b u_{k-1}, u branco (var su2), y = x + v (var sv2)
# plim a_hat = a * sx2 / (sx2 + sv2),  sx2 = b^2 su2 / (1 - a^2);  plim b_hat = b
a, b, su2 = -0.9, 0.1, 1.0
sx2 = b ** 2 * su2 / (1 - a ** 2)
snr_db = np.linspace(-5, 40, 60)
sv2 = sx2 / 10 ** (snr_db / 10)
a_th = a * sx2 / (sx2 + sv2)
mc_snr = np.array([0, 5, 10, 15, 20, 30]); mc = []
for s in mc_snr:
    est = []
    for rep in range(30):
        N = 5000; u = rng.normal(0, 1, N); x = np.zeros(N)
        for k in range(1, N): x[k] = -a * x[k - 1] + b * u[k - 1]
        y = x + rng.normal(0, np.sqrt(sx2 / 10 ** (s / 10)), N)
        Phi = np.c_[-y[:-1], u[:-1]]; th = np.linalg.lstsq(Phi, y[1:], rcond=None)[0]
        est.append(th)
    est = np.array(est); mc.append([est[:, 0].mean(), est[:, 0].std(), est[:, 1].mean()])
mc = np.array(mc)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.3))
ax[0].plot(snr_db, -a_th, color=NAVY, lw=2.2, label="teoria: $-\\hat a = 0{,}9\\,\\sigma_x^2/(\\sigma_x^2+\\sigma_v^2)$")
ax[0].errorbar(mc_snr, -mc[:, 0], yerr=mc[:, 1], fmt="o", color=RED, label="Monte Carlo (30 × 5000 amostras)")
ax[0].axhline(0.9, color="#9AA5B4", ls="--", lw=1); ax[0].set_xlabel("SNR = $\\sigma_x^2/\\sigma_v^2$ [dB]")
ax[0].set_ylabel("polo estimado"); ax[0].legend(fontsize=10); ax[0].set_title("polo do ARX(1): encolhe para a origem")
g_th = b / (1 + a_th); g_mc = mc[:, 2] / (1 + mc[:, 0])
ax[1].plot(snr_db, g_th / (b / (1 + a)), color=NAVY, lw=2.2, label="teoria")
ax[1].plot(mc_snr, g_mc / (b / (1 + a)), "o", color=RED, label="Monte Carlo")
ax[1].axhline(1, color="#9AA5B4", ls="--", lw=1); ax[1].set_xlabel("SNR [dB]"); ax[1].set_ylabel("ganho DC estimado / verdadeiro")
ax[1].legend(fontsize=10); ax[1].set_title("ganho estático subestimado")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/plano_vies_arx.png"), dpi=170); plt.close(fig)
val["vies_arx1"] = dict(a=a, b=b, mc_snr=mc_snr.tolist(), a_mc=mc[:, 0].tolist(), a_th=(a * sx2 / (sx2 + sx2 / 10 ** (mc_snr / 10))).tolist())

# ===================================================================== 2) Bezout completo x reduzido
Pd = pc.polo2(700, 1.0 - 1e-9)
P2 = Pd.copy()
for _ in range(3): P2 = np.convolve(P2, [1, -0.4])
P = np.convolve(P2, A0)
S_c, R_c, cond_c, _ = pc.bezout(A0, B0, P, Hs, Hr)
Bh = np.convolve(B0, Hr)
def bezout_red(Bq):
    Bh_ = np.convolve(Bq, Hr); M = np.zeros((6, 6))
    for j in range(5): M[j:j + 2, j] = Hs
    M[:len(Bh_), 5] = Bh_
    x = np.linalg.solve(M, P2); return x[:5], x[5], np.linalg.cond(M)
Sp_red, r0_red, cond_r = bezout_red(B0)
def gauss32(M, b_, piv=True):
    M = M.astype(np.float32).copy(); b_ = b_.astype(np.float32).copy(); n = len(b_)
    for k in range(n):
        if piv:
            p = k + np.argmax(abs(M[k:, k])); M[[k, p]] = M[[p, k]]; b_[[k, p]] = b_[[p, k]]
        for i in range(k + 1, n):
            f = M[i, k] / M[k, k]; M[i, k:] -= f * M[k, k:]; b_[i] -= f * b_[k]
    x = np.zeros(n, np.float32)
    for i in range(n - 1, -1, -1): x[i] = (b_[i] - M[i, i + 1:] @ x[i + 1:]) / M[i, i]
    return x.astype(float)
def sylv(Ap, Bp):
    nA, nB = len(Ap) - 1, len(Bp) - 1; N = nA + nB; M = np.zeros((N, N))
    for j in range(nB): M[j:j + nA + 1, j] = Ap
    for j in range(nA): M[j:j + nB + 1, nB + j] = Bp
    return M, nB
M9, nB9 = sylv(np.convolve(A0, Hs), np.convolve(B0, Hr)); Pv = np.zeros(9); Pv[:len(P)] = P
x64 = np.linalg.solve(M9, Pv)
res32 = {}
for piv in (True, False):
    x32 = gauss32(M9, Pv, piv)
    S32 = np.convolve(Hs, x32[:nB9]); R32 = np.convolve(Hr, x32[nB9:])
    res32["pivo" if piv else "sem_pivo"] = dict(err_coef=float(np.max(abs(x32 - x64) / np.maximum(abs(x64), 1e-12))),
                                                 MM=float(pc.margens(A0, B0, S32, R32)["MM"]))
M6 = np.zeros((6, 6))
for j in range(5): M6[j:j + 2, j] = Hs
M6[:len(Bh), 5] = Bh
x6_64 = np.linalg.solve(M6, P2); x6_32 = gauss32(M6, P2, True)
S6 = np.convolve(Hs, x6_32[:5]); R6 = x6_32[5] * np.convolve(Hr, A0)
res32["reduzido_pivo"] = dict(err_coef=float(np.max(abs(x6_32 - x6_64) / np.maximum(abs(x6_64), 1e-12))),
                              MM=float(pc.margens(A0, B0, S6, R6)["MM"]))
# P "invariante" sem A (seis auxiliares em 0,4): robustez
P_semA = Pd.copy()
for _ in range(6): P_semA = np.convolve(P_semA, [1, -0.4])
S_sA, R_sA, _, _ = pc.bezout(A0, B0, P_semA, Hs, Hr)
val["bezout"] = dict(cond_completo=float(cond_c), cond_reduzido=float(cond_r), r0=float(r0_red),
                     dif_S=float(np.max(abs(np.convolve(Hs, Sp_red) - S_c))),
                     dif_R=float(np.max(abs(r0_red * np.convolve(Hr, A0) - R_c))),
                     float32=res32, MM_P_com_A=float(pc.margens(A0, B0, S_c, R_c)["MM"]),
                     MM_P_sem_A=float(pc.margens(A0, B0, S_sA, R_sA)["MM"]))
g_test = {}
for g in (0.8, 1.2):
    Spg, r0g, _ = bezout_red(B0 * g); g_test[str(g)] = dict(r0_vezes_g=float(r0g * g), Sp_igual=bool(np.allclose(Spg, Sp_red)))
val["bezout"]["ganho"] = g_test

# ===================================================================== 3) troca de coeficientes: realizacoes
def projeto_red(fn):
    Pd_ = pc.polo2(fn, 1.0 - 1e-9); P2_ = Pd_.copy()
    for _ in range(3): P2_ = np.convolve(P2_, [1, -0.4])
    M = np.zeros((6, 6))
    for j in range(5): M[j:j + 2, j] = Hs
    M[:len(Bh), 5] = Bh
    x = np.linalg.solve(M, P2_)
    Sp = x[:5]; R = x[5] * np.convolve(Hr, A0); S = np.convolve(Hs, Sp)
    return S, Sp, R
SA, SpA, RA = projeto_red(700); SB, SpB, RB = projeto_red(1000)
y0, u0 = 6.3, 0.30

def sim_troca(forma, k_troca, k_degrau=None, n=500):
    r = np.full(n, y0)
    if k_degrau is not None: r[k_degrau:] = y0 + 0.5
    y = np.full(n, y0); yd = np.zeros(n); u = np.full(n, u0); du = np.zeros(n)
    nS, nR = len(SA) - 1, len(RA) - 1; nx = max(nS, nR)
    x = None
    for k in range(n):
        acc = 0.0
        for i in range(1, len(A0)):
            if k - i >= 0: acc -= A0[i] * yd[k - i]
        for i in range(len(B0)):
            if k - i >= 0: acc += B0[i] * (u[k - i] - u0)
        yd[k] = acc; y[k] = y0 + yd[k]
        S, Sp, R = (SA, SpA, RA) if k < k_troca else (SB, SpB, RB); T = float(np.sum(R))
        Y = lambda j: y[k - j] if k - j >= 0 else y0
        U = lambda j: u[k - j] if k - j >= 0 else u0
        if forma == "direta":
            v = T * r[k] - sum(R[i] * Y(i) for i in range(nR + 1)) - sum(S[i] * U(i) for i in range(1, nS + 1))
            u[k] = v
        elif forma == "incremental":
            # S' du = R(1) e - Rbar dy,  R = R(1) + (1 - q^-1) Rbar
            Rb = np.zeros(nR); acc_r = 0.0
            for i in range(nR): acc_r += R[i]; Rb[i] = acc_r - T   # coef. de Rbar
            e = r[k] - y[k]
            rhs = T * e - sum(Rb[i] * (Y(i) - Y(i + 1)) for i in range(nR))
            dU = lambda j: du[k - j] if k - j >= 0 else 0.0
            du[k] = rhs - sum(Sp[i] * dU(i) for i in range(1, len(Sp)))
            u[k] = U(1) + du[k]
        elif forma == "observavel":   # forma direta II transposta (observavel)
            if x is None:
                x = np.zeros(nx)
                for _ in range(3000):    # estado de equilibrio com o conjunto A
                    uu = x[0] + T * y0 - R[0] * y0
                    x = np.array([(x[i] if i < nx else 0.0) - (S[i] if i <= nS else 0) * uu - (R[i] if i <= nR else 0) * y0
                                  for i in range(1, nx + 1)])
            uu = x[0] + T * r[k] - R[0] * y[k]; u[k] = uu
            x = np.array([(x[i] if i < nx else 0.0) - (S[i] if i <= nS else 0) * uu - (R[i] if i <= nR else 0) * y[k]
                          for i in range(1, nx + 1)])
    return y, u

cen = {"troca em regime (k=150)": dict(k_troca=150, k_degrau=None),
       "troca no transitório (degrau k=100, troca k=106)": dict(k_troca=106, k_degrau=100)}
fig, ax = plt.subplots(2, 2, figsize=(11.5, 6.4), sharex="col")
cores = {"direta": NAVY, "incremental": GREEN, "observavel": RED}
rot = {"direta": "direta", "incremental": "incremental", "observavel": "observável (TDF2)"}
estilos = {"direta": "-", "incremental": "--", "observavel": "-"}
saltos = {}
for j, (tit, c) in enumerate(cen.items()):
    t_ = (np.arange(500) - c["k_troca"]) * Ts * 1e3
    saltos[tit] = {}
    for forma in ("direta", "incremental", "observavel"):
        y_, u_ = sim_troca(forma, **c)
        ax[0, j].plot(t_, y_, color=cores[forma], ls=estilos[forma], lw=2, label=rot[forma])
        ax[1, j].plot(t_, u_, color=cores[forma], ls=estilos[forma], lw=2)
        k0 = c["k_troca"]; saltos[tit][forma] = dict(du_salto=float(abs(u_[k0] - u_[k0 - 1])),
                                                       dy_max=float(np.max(abs(y_[k0:] - (y0 + (0.5 if c["k_degrau"] is not None else 0))))) if c["k_degrau"] is None else float(np.max(y_[k0:k0 + 100])))
    ax[0, j].axvline(0, color="#9AA5B4", ls=":", lw=1.2); ax[1, j].axvline(0, color="#9AA5B4", ls=":", lw=1.2)
    ax[0, j].set_title(tit, fontsize=12); ax[1, j].set_xlabel("tempo desde a troca [ms]")
    ax[0, j].set_xlim(-1, 4); ax[1, j].set_xlim(-1, 4); ax[0, j].set_ylim(0, 10); ax[1, j].set_ylim(0.1, 0.42)
ax[0, 0].set_ylabel("$v_o$ [V]"); ax[1, 0].set_ylabel("duty"); ax[0, 0].legend(fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/plano_bumpless.png"), dpi=170); plt.close(fig)
val["troca"] = saltos

# ===================================================================== 4) fisica para LPV
VF_m, r_m = 2.44, 1.59
def G_s(Vs_, R_):
    num = [(Vs_ + VF_m) / (L * C)]; den = [1, r_m / L + 1 / (R_ * C), (1 + r_m / R_) / (L * C)]
    return num, den
Rs = np.array([5, 7.5, 10, 15, 20]); mig = []
fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
th = np.linspace(0, np.pi / 2, 200); ax[0].plot(np.cos(th), np.sin(th), color="#C5CCD6", lw=1)
cm = plt.get_cmap("viridis")
for i, R_ in enumerate(Rs):
    num, den = G_s(30, R_); n_, d_, _ = signal.cont2discrete((num, den), Ts, "zoh")
    pz_ = np.roots(d_); s_ = np.roots(den); wn = abs(s_[0]); z_ = -s_[0].real / wn
    mig.append(dict(R=float(R_), f_n=float(wn / 2 / np.pi), zeta=float(z_), ganho=float((30 + VF_m) * R_ / (R_ + r_m))))
    ax[0].plot(pz_.real, pz_.imag, "x", ms=10, mew=2, color=cm(i / (len(Rs) - 1)), label=f"R = {R_:g} Ω")
ax[0].set_xlim(0.7, 1.0); ax[0].set_ylim(0, 0.35); ax[0].set_aspect("equal"); ax[0].legend(fontsize=9)
ax[0].set_xlabel("Re $z$"); ax[0].set_ylabel("Im $z$"); ax[0].set_title("polos do modelo médio × carga $R$")
fq = np.logspace(1.5, 4, 400); w = 2 * np.pi * fq
for Vs_, c in ((24, ORANGE), (27, GREEN), (30, NAVY)):
    num, den = G_s(Vs_, 10); _, H = signal.freqs(num, den, w)
    ax[1].semilogx(fq, 20 * np.log10(abs(H)), color=c, lw=2, label=f"$V_s$ = {Vs_} V")
    ax[1].semilogx(fq, 20 * np.log10(abs(H) / (Vs_ + VF_m) * (30 + VF_m)), color="#222", lw=1.4, ls=(0, (2, 3)),
                   label="normalizados (colapsam)" if Vs_ == 30 else None)
ax[1].set_xlabel("frequência [Hz]"); ax[1].set_ylabel("$|G|$ [dB]"); ax[1].legend(fontsize=10)
ax[1].set_title("efeito de $V_s$ e normalização por $V_s+V_F$")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/plano_lpv_fisica.png"), dpi=170); plt.close(fig)
val["lpv_fisica"] = mig

# ===================================================================== 5) SPC (DeePC sem restricoes) -> RST
def dados_oe(N, sigma, seed):
    rg = np.random.default_rng(seed)
    u = prbs(N, 0.02) - 0.30
    x = lfilter(B0, A0, u)
    return u, x + rg.normal(0, sigma, N)

def spc_rst(u, y, p=6, f=25, lam=1e-3, w_du=1.0):
    du = np.r_[0.0, np.diff(u)]                         # entrada incremental -> integrador
    N = len(u); cols = range(p, N - f)
    Wp = np.array([np.r_[du[k - p:k], y[k - p + 1:k + 1]] for k in cols]).T      # passado: du_{k-p..k-1}, y_{k-p+1..k}
    Uf = np.array([du[k:k + f] for k in cols]).T                                   # futuro: du_k..du_{k+f-1}
    Yf = np.array([y[k + 1:k + f + 1] for k in cols]).T                            # futuro: y_{k+1}..y_{k+f}
    Z = np.vstack([Wp, Uf]); Lz = Yf @ np.linalg.pinv(Z)
    Lw, Lu = Lz[:, :2 * p], Lz[:, 2 * p:]
    K = np.linalg.solve(Lu.T @ Lu + lam * np.eye(f), Lu.T)                          # du_f = K (r 1 - Lw wp)
    kr = K[0] @ np.ones(f); kw = K[0] @ Lw
    alpha = kw[:p]                  # coef. de du_{k-p..k-1}
    beta = kw[p:]                   # coef. de y_{k-p+1..k}
    Sp = np.r_[1.0, alpha[::-1]]    # S' = 1 + sum alpha_i q^-i  (du_{k-1} primeiro)
    R = beta[::-1]                  # R = sum beta_i q^-i (y_k primeiro)
    S = np.convolve(Hs, Sp)
    return S, R, kr

spc = {}
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.4))
r_ = np.full(400, y0); r_[50:] = y0 + 0.5; t_ = (np.arange(400) - 50) * Ts * 1e3
yo, uo = pc.sim_mf(A0, B0, pc.S_rst, pc.R_rst, pc.T_rst, r_, quant=False)
ax[0].plot(t_, yo, color=NAVY, lw=2.4, label="RST pelo modelo OE")
ax[1].plot(t_, uo, color=NAVY, lw=2.4)
casos = ((0.006, 1e3, ORANGE, "SPC: 6 mV, $\\lambda=10^3$"),
         (0.006, 3e4, GREEN, "SPC: 6 mV, $\\lambda=3\\cdot10^4$"),
         (0.05, 3e4, "#7B4FD0", "SPC: 50 mV, $\\lambda=3\\cdot10^4$"))
for (sig, lam, cor, lab) in casos:
    u, y = dados_oe(6000, sig, 11)
    S_, R_, kr = spc_rst(u, y, p=6, lam=lam)
    T_ = float(np.sum(R_))                                # impoe T = R(1) (erro nulo em regime)
    ok, raio = pc.estavel(A0, B0, S_, R_)
    m = pc.margens(A0, B0, S_, R_) if ok else None
    met = None
    if ok:
        ys, us = pc.sim_mf(A0, B0, S_, R_, T_, r_, quant=False)
        rel = (ys[50:] - y0) / 0.5; fora = np.flatnonzero(abs(rel - 1) > 0.05)
        met = dict(t90_ms=float(np.argmax(rel >= 0.9) * Ts * 1e3), acomod_ms=float((fora[-1] + 1) * Ts * 1e3) if len(fora) else 0.0,
                   sobressinal=float(100 * max(0, rel.max() - 1)))
        ax[0].plot(t_, ys, color=cor, lw=1.8, ls="--", label=lab); ax[1].plot(t_, us, color=cor, lw=1.6, ls="--")
    spc[f"sigma={sig}, lambda={lam:g}"] = dict(estavel=ok, raio=raio, MM=None if m is None else m["MM"],
                                               atraso_Ts=None if m is None else m["atraso_Ts"],
                                               fc_Hz=None if m is None else m["fc_Hz"], kr=float(kr), R1=T_, resposta=met)
ax[0].step(t_, r_, where="post", color=RED, ls=":", lw=1.2, label="referência")
for a_ in ax: a_.set_xlim(-0.5, 5); a_.set_xlabel("tempo [ms]")
ax[0].set_ylabel("$v_o$ [V]"); ax[1].set_ylabel("duty"); ax[0].legend(fontsize=9)
ax[0].set_title("SPC obtido só de dados, aplicado ao modelo OE"); ax[1].set_title("esforço de controle")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/plano_spc.png"), dpi=170); plt.close(fig)
val["spc"] = spc

json.dump(val, open(os.path.join(HERE, "plano_valores.json"), "w"), indent=1, default=float)
print(json.dumps({k: val[k] for k in ("bezout", "troca", "lpv_fisica", "spc")}, indent=1, default=float))
print("vies MC:", np.round(mc[:, 0], 3), "teoria:", np.round(val["vies_arx1"]["a_th"], 3))
