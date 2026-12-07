"""
Projeto de controladores PI e RST para o buck, sobre o modelo OE 3-3-2 do
ensaio 2 (Testeident_02.csv, leitura calibrada em volts reais).

Planta (q^-1 = atraso de uma amostra, Ts = 50 us):
    y = q^-2 B(q^-1) / A(q^-1) u ,  B(0) != 0   ->  B_total = [0, 0, b0, b1, b2]
Entrada: razao ciclica d (absoluta); saida: Vo lido pelo ADC [V].

Controladores (absolutos, com integrador; anti-windup pelos u saturados):
    PI : u_k = u_{k-1} + q0 e_k + q1 e_{k-1}          (q0 = Kp + Ki Ts, q1 = -Kp)
    RST: S(q^-1) u = T r - R(q^-1) y ,  S = (1 - q^-1) S',  R = (1 + q^-1) R',  T = R(1)

Uso:  python3 -I Analise/projeto_controle.py
Saidas: Firmware_PI/controle_pi.h, Firmware_RST/controle_rst.h,
        Analise/projeto_controle.json, imgs/ctrl_*.png
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

Ts_ = Ts
# ------------------------------------------------------------ plantas
r2 = json.load(open(os.path.join(HERE, "resultados_real_Testeident_02.json")))
r1 = json.load(open(os.path.join(HERE, "resultados_real.json")))
cal1 = json.load(open(os.path.join(HERE, "calibracao.json")))["cal_ganho"] / 10.0   # ensaio 1 -> volts reais

def planta(a, b, ganho=1.0):
    return dict(A=np.r_[1.0, a], B=np.r_[0.0, 0.0, ganho * np.asarray(b)])

OE2 = planta(r2["oe"]["f"], r2["oe"]["b"])                    # modelo de projeto
plantas = {
    "OE ensaio 2 (projeto)": OE2,
    "ARX ensaio 2": planta(r2["arx"]["a"], r2["arx"]["b"]),
    "OE ensaio 1 (x0,651)": planta(r1["oe"]["f"], r1["oe"]["b"], cal1),
    "OE ensaio 2, ganho x0,8": planta(r2["oe"]["f"], r2["oe"]["b"], 0.8),
    "OE ensaio 2, ganho x1,2": planta(r2["oe"]["f"], r2["oe"]["b"], 1.2),
}
# modelo medio atualizado (V_F, r medidos), discretizado ZOH + 1 amostra (teste conservador)
VF_m, r_m = 2.44, 1.59
n_a, d_a, _ = signal.cont2discrete(([(Vs + VF_m) / (L * C)], [1, r_m / L + 1 / (R * C), (1 + r_m / R) / (L * C)]), Ts_, "zoh")
n_a = np.trim_zeros(np.atleast_1d(n_a.squeeze()), "f")
plantas["Médio atualizado (físico)"] = dict(A=np.asarray(d_a, float), B=np.r_[0.0, 0.0, n_a])

# ------------------------------------------------------------ utilitarios
W = np.linspace(1e-4, np.pi, 20000)                 # frequencia normalizada [rad/amostra]
QI = np.exp(-1j * W)                                # q^-1 em z = e^{jw}
pz = lambda p: np.polyval(np.asarray(p)[::-1], QI)  # avalia polinomio em q^-1
conv = lambda a, b: np.convolve(a, b)

def polos_mf(A, B, S, R):
    Pc = padd(conv(A, S), conv(B, R))       # polinomio caracteristico A S + B R (em q^-1)
    return np.roots(Pc), Pc

def padd(a, b):
    n = max(len(a), len(b)); out = np.zeros(n); out[:len(a)] += a; out[:len(b)] += b; return out

def margens(A, B, S, R):
    """Malha L = B R / (A S). Retorna MF [graus], MG [dB], margem de modulo, margem de atraso [Ts], wc."""
    Lw = pz(B) * pz(R) / (pz(A) * pz(S))
    mag = abs(Lw); ph = np.unwrap(np.angle(Lw))
    mm = float(np.min(abs(1 + Lw)))
    # cruzamentos de ganho (|L| = 1)
    ic = np.flatnonzero(np.diff(np.sign(mag - 1)) != 0)
    mf, atraso, wc = np.inf, np.inf, None
    for i in ic:
        pm_i = (np.degrees(np.angle(Lw[i])) + 180 + 180) % 360 - 180
        d_i = np.radians(pm_i) / W[i] if pm_i > 0 else 0.0
        if pm_i < mf: mf = pm_i
        if d_i < atraso: atraso, wc = d_i, W[i]
    # cruzamento de fase (-180)
    ang = np.angle(Lw)
    ip = np.flatnonzero((np.diff(np.sign(ang)) != 0) & (abs(ang[:-1]) > 2.5))
    mg = min([-20 * np.log10(mag[i]) for i in ip], default=np.inf)
    return dict(MF=float(mf), MG=float(mg), MM=mm, atraso_Ts=float(atraso), wc=wc,
                fc_Hz=None if wc is None else float(wc / (2 * np.pi * Ts_)))

def estavel(A, B, S, R):
    p, _ = polos_mf(A, B, S, R)
    return bool(np.max(abs(p)) < 1 - 1e-9), float(np.max(abs(p)))

# ------------------------------------------------------------ PI
# PI como RST: S = 1 - q^-1, R = q0 + q1 q^-1, T = R(1) = q0 + q1 (sem kick? usa erro: T = R)
def pi_SR(Kp, KiTs):
    return np.array([1.0, -1.0]), np.array([Kp + KiTs, -Kp])

A0, B0 = OE2["A"], OE2["B"]
melhor = None
for Kp in np.linspace(0.0, 0.03, 61):
    for KiTs in np.logspace(-4, -1.3, 160):
        S_, R_ = pi_SR(Kp, KiTs)
        ok, _ = estavel(A0, B0, S_, R_)
        if not ok: continue
        m = margens(A0, B0, S_, R_)
        if m["MF"] >= 60 and m["MG"] >= 10 and m["MM"] >= 0.5:
            if melhor is None or KiTs > melhor[1] + 1e-12 or (abs(KiTs - melhor[1]) < 1e-12 and Kp < melhor[0]):
                melhor = (Kp, KiTs, m)
Kp, KiTs, m_pi = melhor
S_pi, R_pi = pi_SR(Kp, KiTs)
print("PI: Kp = %.5f  Ki = %.2f (Ki*Ts = %.6f)" % (Kp, KiTs / Ts_, KiTs), m_pi)

# ------------------------------------------------------------ RST (Landau)
def bezout(A, B, P, Hs, Hr):
    """Resolve (A Hs) S' + (B Hr) R' = P, grau minimo. Retorna S = Hs S', R = Hr R'."""
    Ap, Bp = conv(A, Hs), conv(B, Hr)
    nA, nB = len(Ap) - 1, len(Bp) - 1
    nS, nR = nB - 1, nA - 1
    N = nA + nB
    M = np.zeros((N, N))
    for j in range(nS + 1): M[j:j + nA + 1, j] = Ap
    for j in range(nR + 1): M[j:j + nB + 1, nS + 1 + j] = Bp
    Pv = np.zeros(N); Pv[:len(P)] = P
    x = np.linalg.solve(M, Pv)
    Sp, Rp = x[:nS + 1], x[nS + 1:]
    S, Rr = conv(Hs, Sp), conv(Hr, Rp)
    res = np.max(abs(padd(conv(A, S), conv(B, Rr)) - padd(Pv, [0])))
    return S, Rr, float(np.linalg.cond(M)), float(res)

def polo2(fn, zeta):
    wn = 2 * np.pi * fn
    s = -zeta * wn + 1j * wn * np.sqrt(1 - zeta ** 2)
    z = np.exp(s * Ts_)
    return np.real(np.poly([z, np.conj(z)]))          # em z: 1 + p1 z^-1 + p2 z^-2 (mesmos coef.)

Hs, Hr = np.array([1.0, -1.0]), np.array([1.0, 1.0])
cands = []
for fn in (300, 400, 500, 600, 700, 800, 1000):
    for zeta in (0.8, 0.9, 1.0 - 1e-6):
        for aux in (0.0, 0.2, 0.4):
            Pd = polo2(fn, zeta)
            P = conv(Pd, A0)                           # mantem os polos (bem amortecidos) da planta
            nP_max = len(conv(A0, Hs)) - 1 + len(conv(B0, Hr)) - 1 - 1
            while len(P) - 1 < nP_max: P = conv(P, [1.0, -aux])
            try:
                S_, R_, cnd, res = bezout(A0, B0, P, Hs, Hr)
            except np.linalg.LinAlgError:
                continue
            m = margens(A0, B0, S_, R_)
            rob = all(estavel(p_["A"], p_["B"], S_, R_)[0] for k_, p_ in plantas.items() if "Médio" not in k_)
            cands.append(dict(fn=fn, zeta=round(zeta, 2), aux=aux, S=S_, R=R_, cond=cnd, res=res, m=m, rob=rob))
ok_c = [c for c in cands if c["m"]["MM"] >= 0.5 and c["m"]["atraso_Ts"] >= 1.0 and c["rob"] and c["res"] < 1e-8]
print("RST candidatos aceitos:", len(ok_c), "de", len(cands))
for c in sorted(ok_c, key=lambda c: -c["fn"])[:8]:
    print("  fn=%4d zeta=%.2f aux=%.1f  MM=%.2f atraso=%.2f Ts MF=%.0f MG=%.1f dB cond=%.1e" %
          (c["fn"], c["zeta"], c["aux"], c["m"]["MM"], c["m"]["atraso_Ts"], c["m"]["MF"], c["m"]["MG"], c["cond"]))

# escolha: polo dominante 700 Hz, zeta = 1, auxiliares em 0,4 (maior margem de atraso e de modulo
# entre os candidatos rapidos)
esc = [c for c in ok_c if c["fn"] == 700 and c["zeta"] == 1.0 and c["aux"] == 0.4][0]
S_rst, R_rst = esc["S"], esc["R"]
T_rst = float(np.sum(R_rst))                        # T = R(1): ganho estatico unitario (S(1) = 0)
m_rst = esc["m"]
print("RST escolhido: fn=700 Hz zeta=1 aux=0.4", m_rst, "cond=%.1e res=%.1e" % (esc["cond"], esc["res"]))

# ------------------------------------------------------------ simulacao em malha fechada
y0, u0 = 6.30, 0.30
UMIN, UMAX = 0.10, 0.38
LSB_V = VREF / NADC * 6.51                         # LSB do ADC em volts de Vo (calibracao medida)
Nsim = 1500
rref = np.full(Nsim, y0); rref[100:800] = y0 + 0.5  # ensaio do firmware: +0,5 V e volta

def sim_mf(A, B, S, R, T, r, ruido=0.0, seed=0, quant=True):
    """S u = T r - R y (T escalar ou polinomio), u saturado, planta A yd = B ud."""
    rng = np.random.default_rng(seed)
    T = np.atleast_1d(T); n = len(r)
    y = np.full(n, y0); yd = np.zeros(n); u = np.full(n, u0)
    hist = 8
    for k in range(n):
        acc = 0.0
        for i in range(1, len(A)):
            if k - i >= 0: acc -= A[i] * yd[k - i]
        for i in range(len(B)):
            if k - i >= 0: acc += B[i] * (u[k - i] - u0)
        yd[k] = acc
        yk = y0 + yd[k] + (rng.normal(0, ruido) if ruido else 0.0)
        y[k] = np.round(yk / LSB_V) * LSB_V if quant else yk
        v = 0.0
        for i in range(len(T)): v += T[i] * (r[k - i] if k - i >= 0 else r[0])
        for i in range(len(R)): v -= R[i] * (y[k - i] if k - i >= 0 else y0)
        for i in range(1, len(S)): v -= S[i] * (u[k - i] if k - i >= 0 else u0)
        u[k] = min(max(v / S[0], UMIN), UMAX)
    return y, u

def metricas(y, u, r, k0=100, k1=800):
    seg = y[k0:k1]; dy = r[k0] - r[k0 - 1]
    yrel = (seg - y[k0 - 1]) / dy
    t = np.arange(len(seg)) * Ts_ * 1e3
    i10 = np.argmax(yrel >= 0.1); i90 = np.argmax(yrel >= 0.9)
    fora = np.flatnonzero(abs(yrel - 1) > 0.05)
    return dict(subida_ms=float(t[i90] - t[i10]), sobressinal=float(100 * max(0, yrel.max() - 1)),
                acomod_5_ms=float(t[fora[-1] + 1]) if len(fora) else 0.0,
                du_max=float(np.max(abs(u - u0))))

ctrl = {"PI": (S_pi, R_pi, R_pi), "RST": (S_rst, R_rst, T_rst)}
res_sim = {}
for nome, (S_, R_, T_) in ctrl.items():
    yl, ul = sim_mf(A0, B0, S_, R_, T_, rref, quant=False)
    yn, un = sim_mf(A0, B0, S_, R_, T_, rref, ruido=0.11, seed=1)
    met = metricas(yl, ul, rref)
    met["u_std_ruido"] = float(np.std(un[1000:1500] - np.mean(un[1000:1500])))
    met["y_std_ruido"] = float(np.std(yn[1000:1500] - np.mean(yn[1000:1500])))
    res_sim[nome] = dict(met=met, yl=yl, ul=ul, yn=yn, un=un)
    print(nome, {k: round(v, 4) for k, v in met.items()})

# robustez: estabilidade e margem de modulo em cada planta
rob = {}
for nome, (S_, R_, T_) in ctrl.items():
    rob[nome] = {}
    for kp_, p_ in plantas.items():
        ok, rho = estavel(p_["A"], p_["B"], S_, R_)
        mm = margens(p_["A"], p_["B"], S_, R_)["MM"] if ok else None
        rob[nome][kp_] = dict(estavel=ok, raio=rho, MM=mm)
    print(nome, {k: ("ok MM=%.2f" % v["MM"]) if v["estavel"] else "INSTAVEL" for k, v in rob[nome].items()})

# float32: coeficientes como o C28x vai usar
f32 = {}
for nome, (S_, R_, T_) in ctrl.items():
    S32, R32 = np.float32(S_).astype(float), np.float32(R_).astype(float)
    p64 = np.max(abs(polos_mf(A0, B0, S_, R_)[0])); p32 = np.max(abs(polos_mf(A0, B0, S32, R32)[0]))
    f32[nome] = dict(raio64=float(p64), raio32=float(p32))
print("float32:", f32)

# ------------------------------------------------------------ figuras
tms = np.arange(Nsim) * Ts_ * 1e3
def fig_degrau(nome, arq):
    d_ = res_sim[nome]
    fig, ax = plt.subplots(2, 1, figsize=(11, 6.0), sharex=True)
    ax[0].plot(tms, d_["yn"], color="#C5CCD6", lw=1.0, label="com ruído (0,11 V rms) e ADC")
    ax[0].plot(tms, d_["yl"], color=NAVY, lw=2.2, label="sem ruído")
    ax[0].step(tms, rref, where="post", color=RED, ls="--", lw=1.6, label="referência")
    ax[0].set_ylabel("$v_o$ [V]"); ax[0].legend(loc="upper right", fontsize=12)
    ax[1].plot(tms, d_["un"], color="#C5CCD6", lw=1.0)
    ax[1].plot(tms, d_["ul"], color=NAVY, lw=2.0)
    ax[1].set_ylabel("razão cíclica $d$"); ax[1].set_xlabel("tempo [ms]")
    for a_ in ax: a_.set_xlim(2, 60)
    fig.tight_layout(); fig.savefig(os.path.join(ROOT, arq), dpi=160); plt.close(fig)
fig_degrau("PI", "imgs/ctrl_pi_degrau.png"); fig_degrau("RST", "imgs/ctrl_rst_degrau.png")

def fig_zoom(arq):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
    sl = slice(90, 200); t_ = (np.arange(Nsim)[sl] - 100) * Ts_ * 1e3
    for nome, c in (("PI", ORANGE), ("RST", NAVY)):
        ax[0].plot(t_, res_sim[nome]["yl"][sl], color=c, lw=2.2, label=nome)
        ax[1].plot(t_, res_sim[nome]["ul"][sl], color=c, lw=2.2, label=nome)
    ax[0].step(t_, rref[sl], where="post", color=RED, ls="--", lw=1.4, label="referência")
    ax[0].set_ylabel("$v_o$ [V]"); ax[1].set_ylabel("razão cíclica $d$")
    for a_ in ax: a_.set_xlabel("tempo após o degrau [ms]"); a_.legend(fontsize=12)
    fig.tight_layout(); fig.savefig(os.path.join(ROOT, arq), dpi=160); plt.close(fig)
fig_zoom("imgs/ctrl_comparacao.png")

def fig_freq(nome, S_, R_, arq):
    f_hz = W / (2 * np.pi * Ts_)
    Lw = pz(B0) * pz(R_) / (pz(A0) * pz(S_)); Sens = 1 / (1 + Lw)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    ax[0].semilogx(f_hz, 20 * np.log10(abs(Lw)), color=NAVY, lw=2.2)
    ax[0].axhline(0, color="#9AA5B4", lw=1); ax[0].set_ylabel("$|L|$ [dB]"); ax[0].set_title("malha aberta $L=GC$")
    ax[0].set_ylim(-60, 60)
    ax[1].semilogx(f_hz, 20 * np.log10(abs(Sens)), color=RED, lw=2.2, label="$|S_{yp}|$")
    ax[1].axhline(-20 * np.log10(0.5), color="#9AA5B4", ls="--", lw=1.2, label="limite: margem de módulo 0,5 (6 dB)")
    ax[1].set_ylabel("dB"); ax[1].set_title("sensibilidade $1/(1+L)$"); ax[1].legend(fontsize=11, loc="lower right")
    for a_ in ax: a_.set_xlabel("frequência [Hz]"); a_.set_xlim(20, 1e4)
    fig.tight_layout(); fig.savefig(os.path.join(ROOT, arq), dpi=160); plt.close(fig)
fig_freq("PI", S_pi, R_pi, "imgs/ctrl_pi_freq.png"); fig_freq("RST", S_rst, R_rst, "imgs/ctrl_rst_freq.png")

def fig_rob(nome, arq):
    S_, R_, T_ = ctrl[nome]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    cores = [NAVY, RED, GREEN, "#7B4FD0", "#2795B0", ORANGE]
    sl = slice(90, 260); t_ = (np.arange(Nsim)[sl] - 100) * Ts_ * 1e3
    for (kp_, p_), c in zip(plantas.items(), cores):
        if not rob[nome][kp_]["estavel"]:
            ax.plot([], [], color=c, label=f"{kp_}: instável"); continue
        y_, _ = sim_mf(p_["A"], p_["B"], S_, R_, T_, rref, quant=False)
        ax.plot(t_, y_[sl], color=c, lw=2.0 if "projeto" in kp_ else 1.4, ls="-" if "projeto" in kp_ else "--", label=kp_)
    ax.step(t_, rref[sl], where="post", color="#9AA5B4", lw=1.2)
    ax.set_xlabel("tempo após o degrau [ms]"); ax.set_ylabel("$v_o$ [V]"); ax.legend(fontsize=11, loc="lower right")
    fig.tight_layout(); fig.savefig(os.path.join(ROOT, arq), dpi=160); plt.close(fig)
fig_rob("PI", "imgs/ctrl_pi_robustez.png"); fig_rob("RST", "imgs/ctrl_rst_robustez.png")

# polos de malha fechada (RST): desejados x obtidos
fig, ax = plt.subplots(figsize=(5.6, 5.6))
th = np.linspace(0, 2 * np.pi, 400); ax.plot(np.cos(th), np.sin(th), color="#C5CCD6", lw=1)
pr = polos_mf(A0, B0, S_rst, R_rst)[0]; pa = np.roots(A0)
ax.plot(pa.real, pa.imag, "x", ms=11, mew=2.2, color=GREEN, label="polos da planta (mantidos)")
ax.plot(pr.real, pr.imag, "o", ms=9, mfc="none", mew=1.8, color=NAVY, label="malha fechada")
ax.set_aspect("equal"); ax.set_xlim(-0.2, 1.05); ax.set_ylim(-0.6, 0.6); ax.legend(fontsize=10, loc="lower left")
ax.set_xlabel("Re z"); ax.set_ylabel("Im z")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/ctrl_rst_polos.png"), dpi=160); plt.close(fig)

# ------------------------------------------------------------ headers do firmware
def g9(x):
    """Literal float C valido com 9 algarismos (ex.: 1 -> 1.0f, 1e-05 -> 1e-05f)."""
    t = "%.9g" % x
    if "." not in t and "e" not in t: t += ".0"
    return t + "f"
os.makedirs(os.path.join(ROOT, "Firmware_PI"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "Firmware_RST"), exist_ok=True)
with open(os.path.join(ROOT, "Firmware_PI", "controle_pi.h"), "w") as fh:
    fh.write(f"""/*
 * controle_pi.h -- GERADO por Analise/projeto_controle.py (nao editar a mao)
 * PI discreto (forma incremental) projetado sobre o OE 3-3-2 do ensaio 2.
 *   u_k = u_(k-1) + PI_Q0 e_k + PI_Q1 e_(k-1) ,  e = vo_ref - vo   (u = razao ciclica)
 *   Kp = {Kp:.6g} ; Ki = {KiTs / Ts_:.6g} 1/s (Ki*Ts = {KiTs:.6g})
 * Margens no modelo: MF = {m_pi['MF']:.1f} graus, MG = {m_pi['MG']:.1f} dB,
 *   margem de modulo = {m_pi['MM']:.2f}, margem de atraso = {m_pi['atraso_Ts']:.2f} Ts
 */
#ifndef CONTROLE_PI_H_
#define CONTROLE_PI_H_
#define PI_KP   {g9(Kp)}
#define PI_KI   {g9(KiTs / Ts_)}
#define PI_Q0   {g9(R_pi[0])}
#define PI_Q1   {g9(R_pi[1])}
#endif
""")
with open(os.path.join(ROOT, "Firmware_RST", "controle_rst.h"), "w") as fh:
    fh.write(f"""/*
 * controle_rst.h -- GERADO por Analise/projeto_controle.py (nao editar a mao)
 * RST por alocacao de polos (Landau) sobre o OE 3-3-2 do ensaio 2.
 *   S(q^-1) u = T r - R(q^-1) y ;  S = (1-q^-1) S' (integrador), R = (1+q^-1) R'
 *   P = polo duplo em 700 Hz (zeta = 1) x polos da planta x auxiliares em 0,4 ; T = R(1)
 * Margens no modelo: MF = {m_rst['MF']:.1f} graus, MG = {m_rst['MG']:.1f} dB,
 *   margem de modulo = {m_rst['MM']:.2f}, margem de atraso = {m_rst['atraso_Ts']:.2f} Ts
 * Lei com anti-windup:  u_k = ( T r_k - sum R_i y_(k-i) - sum_(i>=1) S_i u_sat(k-i) ) / S_0
 */
#ifndef CONTROLE_RST_H_
#define CONTROLE_RST_H_
#define RST_NR  {len(R_rst) - 1}
#define RST_NS  {len(S_rst) - 1}
#define RST_T   {g9(T_rst)}
static const float RST_R[RST_NR + 1] = {{ {", ".join(g9(x) for x in R_rst)} }};
static const float RST_S[RST_NS + 1] = {{ {", ".join(g9(x) for x in S_rst)} }};
#endif
""")

def lim(m): return {k: (float(v) if v is not None else None) for k, v in m.items() if k != "wc"}
out = dict(planta=dict(A=A0.tolist(), B=B0.tolist()), y0=y0, u0=u0, umin=UMIN, umax=UMAX,
           PI=dict(Kp=float(Kp), Ki=float(KiTs / Ts_), q0=float(R_pi[0]), q1=float(R_pi[1]), margens=lim(m_pi),
                   sim=res_sim["PI"]["met"], robustez=rob["PI"], float32=f32["PI"]),
           RST=dict(R=R_rst.tolist(), S=S_rst.tolist(), T=T_rst, fn=700, zeta=1.0, aux=0.4,
                    cond=esc["cond"], residuo=esc["res"], margens=lim(m_rst),
                    sim=res_sim["RST"]["met"], robustez=rob["RST"], float32=f32["RST"],
                    polos_mf=[[float(p.real), float(p.imag)] for p in polos_mf(A0, B0, S_rst, R_rst)[0]]))
json.dump(out, open(os.path.join(HERE, "projeto_controle.json"), "w"), indent=1)
print("headers e projeto_controle.json gerados")
