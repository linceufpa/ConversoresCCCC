"""
Investigacao da discrepancia entre o modelo identificado (OE, ADC) e o modelo medio.
Dados: Testeident_02.csv (PRBS, leitura calibrada), calibracao.json (multimetro).

 1) limite por grau relativo: quanto v_C pode subir em 1 periodo
 2) teste estatico (chaveado, com DCM) de conjuntos (L, C)
 3) hipoteses de modelo (medio e chaveado amostrado) ajustadas aos dados
 4) modelo corrigido: no de chaveamento (filtro da placa) + Vo (filtro do divisor)
 5) consequencia para a malha fechada (PI e RST): leitura do ADC x tensao real

Uso:  python3 -I Analise/discrepancia.py
Saidas: imgs/disc_*.png, Analise/discrepancia.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT
from scipy.linalg import expm
from scipy.optimize import least_squares

v = np.loadtxt(os.path.join(ROOT, "dados", "Testeident_02.csv"), skiprows=1)
u_raw, y_raw = v[1500:3000], v[3000:]
u = u_raw - u_raw.mean(); y = y_raw - y_raw.mean(); Nid = 1000
r2 = json.load(open(os.path.join(HERE, "resultados_real_Testeident_02.json")))
Vs_, VF_, R_, r_ = 30.0, 2.44, 10.0, 1.59
L0, C0 = 470e-6, 41.6667e-6
val = {}

# ------------------------------------------------------------------ 1) limite por grau relativo
DU = 0.04
step_fir = np.array(r2["degrau"]["fir"])                 # resposta ao degrau (FIR) em volts reais
salto = float(step_fir[2])                              # 1a amostra com efeito (k = 2)
def dv_max(L_, C_, t): return (Vs_ + VF_) * DU * t ** 2 / (2 * L_ * C_)
val["grau_relativo"] = dict(salto_medido=salto, final=float(r2["degrau"]["fir_final"]),
                            dv_max_1T_projeto=dv_max(L0, C0, Ts), dv_max_2T_projeto=dv_max(L0, C0, 2 * Ts),
                            LC_necessario=(Vs_ + VF_) * DU * Ts ** 2 / (2 * salto))

# ------------------------------------------------------------------ simulador chaveado generico
def sim_chav(par, u_in, saidas=("pin",), aquec=300):
    """Estados: iL, vC, f1 (no de chaveamento filtrado), f2 (vo filtrado), 1.
    par: dict(L, C, r, esr, w1, w2, tau1, tau2). Amostra no centro do pulso ON (TBCTR=0).
    Corrente bloqueada em zero no OFF (DCM aproximada por truncamento)."""
    L_, C_, rr, esr = par["L"], par["C"], par["r"], par.get("esr", 0.0)
    w1, w2, t1, t2 = par.get("w1", 0.0), par.get("w2", 1.0), par.get("tau1", 1e-6), par.get("tau2", 1e-6)
    k = R_ / (R_ + esr)
    def A(on):
        vsw = Vs_ if on else -VF_
        a = np.zeros((5, 5))
        a[0, 0] = -(rr + k * esr) / L_; a[0, 1] = -k / L_; a[0, 4] = vsw / L_
        a[1, 0] = k / C_; a[1, 1] = -1 / ((R_ + esr) * C_)
        a[2, 2] = -1 / t1; a[2, 4] = vsw / t1
        a[3, 0] = k * esr / t2; a[3, 1] = k / t2; a[3, 3] = -1 / t2        # vo = k(vC + esr iL)
        return a
    Aon, Aoff = A(True), A(False); cache = {}
    def E(a, dt, key):
        kk = (key, round(dt * 1e12))
        if kk not in cache: cache[kk] = expm(a * dt)
        return cache[kk]
    d0 = u_in[0]; Vo0 = R_ / (R_ + rr) * (d0 * (Vs_ + VF_) - VF_)
    x = np.array([Vo0 / R_, Vo0, d0 * (Vs_ + VF_) - VF_, Vo0, 1.0])
    out = {s: np.zeros(len(u_in)) for s in saidas}
    for kk in range(-aquec, len(u_in)):
        if kk >= 0:
            vo = k * (x[1] + esr * x[0])
            if par.get("tauz") is not None:            # rede de avanco/atraso sobre vo
                rz = par["tauz"] / t2
                pin = w1 * x[2] + w2 * (rz * vo + (1 - rz) * x[3])
            else:
                pin = w1 * x[2] + w2 * x[3]
            for s in saidas:
                out[s][kk] = {"pin": pin, "vo": vo, "iL": x[0]}[s]
        d = u_in[kk - 1] if kk >= 1 else d0
        for dt, on in ((d * Ts / 2, True), ((1 - d) * Ts, False), (d * Ts / 2, True)):
            x = E(Aon if on else Aoff, dt, on) @ x
            if x[0] < 0: x[0] = 0.0
    return out

# ------------------------------------------------------------------ 2) teste estatico de (L, C)
p_oe = [p for p in r2["oe"]["polos_s"] if p[1] > 0][0]; s_ = complex(*p_oe); w0 = abs(s_); ze = -s_.real / w0
LCp = (1 + r_ / R_) / w0 ** 2; a_ = 2 * ze * w0; c2 = 1 / (R_ * LCp); disc = a_ * a_ - 4 * c2 * r_
ramos = {"ramo 1": ((a_ - np.sqrt(disc)) / (2 * c2),), "ramo 2": ((a_ + np.sqrt(disc)) / (2 * c2),)}
ramos = {k: (L_[0], LCp / L_[0]) for k, L_ in ramos.items()}
def vo_regime(L_, C_, d):
    o = sim_chav(dict(L=L_, C=C_, r=r_), np.full(60, d), saidas=("vo",), aquec=3000)["vo"]
    return float(o[-1])
cal = json.load(open(os.path.join(HERE, "calibracao.json")))
dd = cal["d"]; vm = cal["vo_multimetro"]
estat = {}
for nome, (L_, C_) in {"projeto": (L0, C0), **ramos}.items():
    estat[nome] = dict(L_uH=L_ * 1e6, C_uF=C_ * 1e6, vo=[vo_regime(L_, C_, d) for d in dd])
val["estatico"] = dict(medido=vm, d=dd, casos=estat, w0=w0, zeta=ze)

# ------------------------------------------------------------------ 3) hipoteses (chaveado, amostrado)
def ajusta(livres, base, lo, hi):
    def monta(q):
        p = dict(base); p.update({n: q[i] for i, n in enumerate(livres)}); return p
    def res(q):
        o = sim_chav(monta(q), u_raw)["pin"]; return y[:Nid] - (o - o.mean())[:Nid]
    q0 = np.array([base[n] for n in livres], float)
    sol = least_squares(res, q0, bounds=([lo[n] for n in livres], [hi[n] for n in livres]), diff_step=1e-3)
    p = monta(sol.x); o = sim_chav(p, u_raw)["pin"]; o = o - o.mean()
    return float(fit_pct(y[Nid:], o[Nid:])), p, o
lo = dict(w1=-5, w2=-5, tau1=5e-6, tau2=5e-6, esr=0.0, L=1e-4, C=5e-6, r=0.0, tauz=1e-6)
hi = dict(w1=5, w2=5, tau1=3e-3, tau2=3e-3, esr=10.0, L=5e-3, C=5e-4, r=5.0, tauz=2e-2)
base = dict(L=L0, C=C0, r=r_, esr=0.0, w1=0.0, w2=1.0, tau1=1e-6, tau2=270e-6)
hip = {}
casos = [
    ("H0", "nominal, sem ajuste: $v_o$ com filtro do divisor (270 µs)", [], {}),
    ("H1", "$v_o$, filtro livre", ["w2", "tau2"], {}),
    ("H2", "$v_o$ com ESR livre", ["w2", "tau2", "esr"], {}),
    ("H3", "$v_o$, filtro, L e C livres", ["w2", "tau2", "L", "C"], {}),
    ("H4", "só nó de chaveamento filtrado", ["w1", "tau1"], {"w2": 0.0, "w1": 1.0, "tau1": 144e-6}),
    ("H5", "nó de chaveamento + $v_o$ (L, C nominais)", ["w1", "w2", "tau1", "tau2"], {"w1": 1.0, "w2": 0.0, "tau1": 144e-6}),
    ("H6a", "$v_o$ por rede de avanço fixa ($C_1$ sobre $R_1$: 2,7 ms / 270 µs)", ["w2"], {"tauz": 2.7e-3, "tau2": 270e-6}),
    ("H6", "$v_o$ por rede de avanço/atraso livre (L, C nominais)", ["w2", "tauz", "tau2"], {"tauz": 1e-3, "tau2": 200e-6}),
]
for cod, desc_, livres, extra in casos:
    b = dict(base); b.update(extra)
    if livres:
        f, p, o = ajusta(livres, b, lo, hi)
    else:
        o = sim_chav(b, u_raw)["pin"]; o = o - o.mean()             # sem nenhum ajuste
        p = dict(b); f = float(fit_pct(y[Nid:], o[Nid:]))
    hip[cod] = dict(desc=desc_, fit=f, par={k: float(v_) for k, v_ in p.items()}, saida=o)
    print(cod, desc_, "FIT %.1f" % f, {k: round(v_, 6) for k, v_ in p.items() if k in livres})
val["hipoteses"] = {k: dict(desc=v_["desc"], fit=v_["fit"], par=v_["par"]) for k, v_ in hip.items()}
val["hipoteses"]["OE"] = dict(desc="OE 3-3-2 (caixa-preta)", fit=float(r2["oe"]["fit"]))

# ------------------------------------------------------------------ 3b) validacao independente
cal_ = json.load(open(os.path.join(HERE, "calibracao.json")))
def le4(arq):
    vv = np.loadtxt(os.path.join(ROOT, "dados", arq), skiprows=1)
    if arq == "Testeident.csv":                       # PRBS do ensaio 1 (leitura x10, nao calibrada)
        n = len(vv) // 3; return vv[n:2 * n], cal_["cal_ganho"] * vv[2 * n:] / 10.0 + cal_["cal_offset"]
    n = len(vv) // 4
    return vv[2 * n:3 * n], vv[3 * n:]
indep = {}
for arq in ("Testeident.csv", "dados_pi.csv", "dados_rst.csv"):
    ud, yd = le4(arq); ydv = yd - yd.mean(); indep[arq] = {}
    for cod in hip:
        o = sim_chav(hip[cod]["par"], ud)["pin"]; o = o - o.mean()
        indep[arq][cod] = float(fit_pct(ydv, o))
    o = oe_sim(np.array(r2["oe"]["f"]), np.array(r2["oe"]["b"]), 2, ud - ud.mean())
    indep[arq]["OE"] = float(fit_pct(ydv, o - o.mean()))
    print(arq, {k: round(v_, 1) for k, v_ in indep[arq].items()})
val["validacao_independente"] = indep

# ------------------------------------------------------------------ 4) modelo corrigido (H5): figuras
pc_ = hip["H5"]["par"]
tm = np.arange(1500) * Ts * 1e3
oe_sim_ = oe_sim(np.array(r2["oe"]["f"]), np.array(r2["oe"]["b"]), 2, u)
fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(tm, y + y_raw.mean(), color="#9AA5B4", lw=1.8, label="medido (ADC calibrado)")
ax.plot(tm, hip["H0"]["saida"] + y_raw.mean(), color=GREEN, ls="--", lw=1.5, label=f"H0 médio nominal ({hip['H0']['fit']:.0f} %)")
ax.plot(tm, hip["H5"]["saida"] + y_raw.mean(), color=RED, lw=1.8, label=f"H5 corrigido ({hip['H5']['fit']:.1f} %)")
ax.plot(tm, oe_sim_ + y_raw.mean(), color=NAVY, ls=":", lw=1.8, label=f"OE ({r2['oe']['fit']:.1f} %)")
ax.set_xlim(50, 65); ax.set_xlabel("tempo [ms]"); ax.set_ylabel("$v_o$ lido [V]")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.17), ncol=4, fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_validacao.png"), dpi=170); plt.close(fig)

# resposta ao degrau: FIR x H0 x H5, e o que acontece com vC "de verdade" no H5
deg = np.r_[np.full(40, 0.30), np.full(120, 0.30 + DU)]
o5 = sim_chav(pc_, deg, saidas=("pin", "vo", "iL"))
o0 = sim_chav(hip["H0"]["par"], deg, saidas=("pin", "vo"))
k0 = 40; t_ = (np.arange(len(deg)) - k0) * Ts * 1e3
fig, ax = plt.subplots(figsize=(11, 4.8))
ax.plot(np.arange(len(step_fir)) * Ts * 1e3, step_fir, "o", ms=5, color="#6C757D", label="dados (FIR)")
ax.plot(t_, o5["pin"] - o5["pin"][k0 - 1], color=RED, lw=2.2, label="H5: leitura do ADC")
ax.plot(t_, o5["vo"] - o5["vo"][k0 - 1], color=NAVY, lw=2.0, ls="--", label="H5: tensão no capacitor $v_o$")
ax.plot(t_, o0["pin"] - o0["pin"][k0 - 1], color=GREEN, lw=1.8, ls="-.", label="H0: médio nominal")
t_b = np.linspace(0, 2 * Ts, 50)
ax.plot(t_b * 1e3 + Ts * 1e3, dv_max(L0, C0, t_b), color=ORANGE, lw=2.5, label="limite de $v_C$ (grau relativo 2)")
ax.set_xlim(-0.2, 3); ax.set_xlabel("tempo após a mudança do duty [ms]"); ax.set_ylabel("$\\Delta v$ [V] (degrau $\\Delta d = 0{,}04$)")
ax.legend(fontsize=10, loc="lower right")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_degrau.png"), dpi=170); plt.close(fig)
val["degrau_H5"] = dict(pin=(o5["pin"][k0:k0 + 16] - o5["pin"][k0 - 1]).tolist(), vo=(o5["vo"][k0:k0 + 16] - o5["vo"][k0 - 1]).tolist())

# FIT por hipotese (barras)
fig, ax = plt.subplots(figsize=(11, 6.0))
cods = list(hip.keys()) + ["OE"]
f_prbs = [hip[c]["fit"] for c in hip] + [r2["oe"]["fit"]]
f_e1 = [indep["Testeident.csv"][c] for c in cods]
f_pi = [indep["dados_pi.csv"][c] for c in cods]; f_rst = [indep["dados_rst.csv"][c] for c in cods]
yy = np.arange(len(cods)); h = 0.2
ax.barh(yy - 1.5 * h, f_prbs, h, color=NAVY, label="PRBS ensaio 2 (validação)")
ax.barh(yy - 0.5 * h, f_e1, h, color=RED, label="PRBS ensaio 1 (independente)")
ax.barh(yy + 0.5 * h, f_pi, h, color=ORANGE, label="malha fechada PI (independente)")
ax.barh(yy + 1.5 * h, f_rst, h, color=GREEN, label="malha fechada RST (independente)")
ax.set_yticks(yy); ax.set_yticklabels(cods); ax.invert_yaxis(); ax.set_xlim(-60, 100)
ax.set_xlabel("FIT [%]"); ax.axvline(0, color="#6C757D", lw=0.8); ax.grid(axis="y", visible=False)
ax.legend(fontsize=10, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_hipoteses.png"), dpi=170); plt.close(fig)

# curva estatica dos ramos
fig, ax = plt.subplots(figsize=(8.5, 4.6))
ax.plot(dd, vm, "o", ms=10, color="#222", label="multímetro")
for (nome, c_), cor in zip(estat.items(), (GREEN, RED, NAVY)):
    ax.plot(dd, c_["vo"], "s--", color=cor, ms=7, label=f"{nome}: L = {c_['L_uH']:.0f} µH, C = {c_['C_uF']:.1f} µF")
ax.set_xlabel("razão cíclica $d$"); ax.set_ylabel("$V_o$ [V]"); ax.legend(fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_estatico.png"), dpi=170); plt.close(fig)

# diagrama de blocos (H5)
from matplotlib.patches import FancyBboxPatch
fig, ax = plt.subplots(figsize=(12, 4.0)); ax.set_xlim(0, 12.2); ax.set_ylim(0, 3.4); ax.axis("off")
def caixa(x, y_, w, h, txt, cor="#F0F3F7"):
    ax.add_patch(FancyBboxPatch((x, y_), w, h, boxstyle="round,pad=0.02", fc=cor, ec=NAVY, lw=1.6))
    ax.text(x + w / 2, y_ + h / 2, txt, ha="center", va="center", fontsize=11)
def linha(pts, cor=NAVY, seta_fim=True):
    xs, ys = zip(*pts); ax.plot(xs[:-1] + (xs[-1],), ys, color=cor, lw=1.6) if not seta_fim else None
    for (x0, y0), (x1, y1) in zip(pts[:-2], pts[1:-1]): ax.plot([x0, x1], [y0, y1], color=cor, lw=1.6)
    ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="->", color=cor, lw=1.6))
caixa(0.2, 2.3, 1.6, 0.8, "PWM + atraso\n($n_k=2$)"); caixa(2.4, 2.3, 1.8, 0.8, "nó de chaveamento\n$v_{sw}$")
caixa(4.8, 2.3, 1.8, 0.8, "filtro $L$–$C$\n($r$, carga $R$)"); caixa(7.2, 2.3, 1.2, 0.8, "$v_o$")
caixa(2.4, 1.0, 1.8, 0.8, "RC da placa\n$\\tau_1\\approx120\\,\\mu$s", "#FDECEA")
caixa(6.95, 1.0, 1.7, 0.8, "RC do divisor\n$\\tau_2\\approx370\\,\\mu$s", "#FDECEA")
caixa(9.6, 1.0, 0.9, 0.8, "$\\Sigma$"); caixa(11.0, 1.0, 1.0, 0.8, "ADC")
linha([(1.8, 2.7), (2.4, 2.7)]); linha([(4.2, 2.7), (4.8, 2.7)]); linha([(6.6, 2.7), (7.2, 2.7)])
linha([(3.3, 2.3), (3.3, 1.8)]); linha([(7.8, 2.3), (7.8, 1.8)])
linha([(3.3, 1.0), (3.3, 0.45), (10.05, 0.45), (10.05, 1.0)], RED)
linha([(8.65, 1.4), (9.6, 1.4)], RED); linha([(10.5, 1.4), (11.0, 1.4)])
ax.text(0.2, 3.2, "$d_k$", fontsize=13); ax.text(6.2, 0.55, "$w_1>0$", color=RED, fontsize=12)
ax.text(8.75, 1.5, "$w_2<0$", color=RED, fontsize=12); ax.text(11.35, 0.7, "$y_k$", fontsize=13)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_diagrama.png"), dpi=170); plt.close(fig)

# ------------------------------------------------------------------ 5) consequencia em malha fechada (H5)
spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
cal_g, cal_o = cal["cal_ganho"], cal["cal_offset"]
def mf_chav(par, S, R, T, n=260, k_deg=40):
    """Malha fechada com a planta chaveada H5: o controlador ve a leitura (pin calibrado)."""
    r = np.full(n, 6.30); r[k_deg:] = 6.80
    L_, C_, rr = par["L"], par["C"], par["r"]
    w1, w2, t1, t2 = par["w1"], par["w2"], par["tau1"], par["tau2"]
    def A(on):
        vsw = Vs_ if on else -VF_
        a = np.zeros((5, 5)); a[0, 0] = -rr / L_; a[0, 1] = -1 / L_; a[0, 4] = vsw / L_
        a[1, 0] = 1 / C_; a[1, 1] = -1 / (R_ * C_); a[2, 2] = -1 / t1; a[2, 4] = vsw / t1
        a[3, 1] = 1 / t2; a[3, 3] = -1 / t2; return a
    Aon, Aoff = A(True), A(False); cache = {}
    def E(a, dt, key):
        kk = (key, round(dt * 1e12))
        if kk not in cache: cache[kk] = expm(a * dt)
        return cache[kk]
    # regime em d tal que a leitura ~ 6,3
    d_eq = 0.30
    x = np.array([0.6, 6.0, 6.0, 6.0, 1.0])
    for _ in range(4000):
        for dt, on in ((d_eq * Ts / 2, True), ((1 - d_eq) * Ts, False), (d_eq * Ts / 2, True)):
            x = E(Aon if on else Aoff, dt, on) @ x
    leit0 = w1 * x[2] + w2 * x[3]; off = 6.30 - leit0          # alinha a leitura em 6,30 no inicio
    yv, vo, u_ = np.zeros(n), np.zeros(n), np.full(n, d_eq)
    yh = [6.30] * (len(R)); uh = [d_eq] * (len(S))
    for k in range(n):
        yv[k] = w1 * x[2] + w2 * x[3] + off; vo[k] = x[1]
        yh = [yv[k]] + yh[:-1]
        vctl = (T if np.ndim(T) == 0 else np.sum(T)) * r[k] if np.ndim(T) == 0 else sum(T[i] * (r[k - i] if k - i >= 0 else r[0]) for i in range(len(T)))
        vctl -= sum(R[i] * yh[i] for i in range(len(R)))
        vctl -= sum(S[i] * uh[i - 1] for i in range(1, len(S)))
        uk = min(max(vctl / S[0], 0.10), 0.38); u_[k] = uk; uh = [uk] + uh[:-1]
        d = u_[k - 1] if k >= 1 else d_eq
        for dt, on in ((d * Ts / 2, True), ((1 - d) * Ts, False), (d * Ts / 2, True)):
            x = E(Aon if on else Aoff, dt, on) @ x
    return r, yv, vo, u_
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.4))
mf_res = {}
for a_, nome, (S, R, T) in ((ax[0], "PI", (pc.S_pi, pc.R_pi, pc.R_pi)), (ax[1], "RST", (pc.S_rst, pc.R_rst, pc.T_rst))):
    r, yv, vo, u_ = mf_chav(pc_, S, R, T)
    t_ = (np.arange(len(r)) - 40) * Ts * 1e3
    a_.plot(t_, yv, color=RED, lw=2, label="leitura do ADC (o que o controlador vê)")
    a_.plot(t_, vo - vo[39] + 6.30, color=NAVY, lw=2, ls="--", label="$v_o$ no capacitor (H5)")
    a_.step(t_, r, where="post", color="#9AA5B4", ls=":", lw=1.2)
    a_.set_title(f"{nome} sobre a planta corrigida H5"); a_.set_xlabel("tempo [ms]"); a_.set_xlim(-0.5, 8)
    rel = (vo[40:] - vo[39]) / 0.5; fora = np.flatnonzero(abs(rel - 1) > 0.05)
    mf_res[nome] = dict(vo_sobressinal=float(100 * max(0, rel.max() - 1)), vo_acomod_ms=float((fora[-1] + 1) * Ts * 1e3) if len(fora) else 0.0,
                        leitura_sobressinal=float(100 * max(0, ((yv[40:] - yv[39]) / 0.5).max() - 1)))
ax[0].set_ylabel("V"); ax[0].legend(fontsize=9, loc="lower right")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/disc_malha_fechada.png"), dpi=170); plt.close(fig)
val["malha_fechada_H5"] = mf_res

json.dump(val, open(os.path.join(HERE, "discrepancia.json"), "w"), indent=1, default=float)
print(json.dumps({k: val[k] for k in ("grau_relativo", "estatico", "malha_fechada_H5")}, indent=1, default=float))
