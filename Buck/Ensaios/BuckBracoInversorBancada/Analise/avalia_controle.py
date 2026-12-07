"""
Avalia um ensaio em MALHA FECHADA (firmware Firmware_PI ou Firmware_RST):
compara o medido com a resposta prevista pelo projeto (modelo OE + mesmo controlador).

Entrada: export do CCS (Memory Browser -> Save Memory, float), 6000 valores a partir de
0xC000 = DadosBuck[4][1500] = t (1500), referencia (1500), duty (1500), Vo (1500).

Uso:  python3 -I Analise/avalia_controle.py <arquivo> PI|RST
Saidas: imgs/mf_<arquivo>.png, Analise/resultados_mf_<arquivo>.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

arq, nome = sys.argv[1], sys.argv[2].upper()
base = os.path.splitext(os.path.basename(arq))[0]
v = np.loadtxt(arq, skiprows=1)
n = len(v) // 4
t, r, u, y = v[:n], v[n:2 * n], v[2 * n:3 * n], v[3 * n:4 * n]

# projeto (simulacao com o mesmo controlador e o modelo OE)
spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
S_, R_, T_ = pc.ctrl[nome]
pc.y0, pc.u0 = float(np.mean(y[:90])), float(np.mean(u[:90]))      # ponto de operacao do ensaio
y_prev, u_prev = pc.sim_mf(pc.A0, pc.B0, S_, R_, T_, r, quant=False)

# Com ~0,1 V de ruido num degrau de 0,5 V, sobressinal/acomodacao do sinal cru nao sao confiaveis:
# compara-se o medido com o previsto (ajuste), e mede-se erro em regime e ruido.
met_p = pc.metricas(y_prev, u_prev, r)
def mm5(x):
    """media movel centrada de 5 amostras (250 us); bordas = NaN (sem artefato)."""
    m = np.convolve(x, np.ones(5) / 5, mode="same"); m[:2] = np.nan; m[-2:] = np.nan; return m
erro_alto = float(np.mean(y[500:800]) - np.mean(r[500:800]))           # erro em regime, patamar alto
erro_baixo = float(np.mean(y[1200:1500]) - np.mean(r[1200:1500]))      # erro em regime, patamar base
ruido = float(np.std(y[1200:1500] - np.mean(y[1200:1500])))
ruido_u = float(np.std(u[1200:1500] - np.mean(u[1200:1500])))

def metr_degrau(yy, k0, janela=40):
    """Metricas na janela de 2 ms apos o degrau, sobre o sinal suavizado (mm5).
    Acomodacao: ultimo instante fora da faixa de 5 % dentro da janela."""
    ys = mm5(yy); dy = r[k0] - r[k0 - 1]; base = np.mean(yy[k0 - 20:k0])
    rel = (ys[k0:k0 + janela] - base) / dy; tt = np.arange(janela) * Ts * 1e3
    i10 = np.argmax(rel >= 0.1); i90 = np.argmax(rel >= 0.9); fora = np.flatnonzero(abs(rel - 1) > 0.05)
    return dict(subida_ms=float(tt[i90] - tt[i10]), sobressinal=float(100 * max(0, np.nanmax(rel) - 1)),
                acomod_5_ms=float(tt[fora[-1] + 1]) if len(fora) and fora[-1] + 1 < janela else (0.0 if not len(fora) else float("nan")))
kd = np.flatnonzero(np.diff(r) != 0) + 1                                # amostras dos degraus
metr = {f"degrau_{i + 1}": dict(medido=metr_degrau(y, k), previsto=metr_degrau(y_prev, k)) for i, k in enumerate(kd)}

tm = t * 1e3
fig = plt.figure(figsize=(12, 7.2))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1])
ax0 = fig.add_subplot(gs[0, :])
ax0.plot(tm, y, color="#9AA5B4", lw=1.0, label="medido")
ax0.plot(tm, y_prev, color=NAVY, lw=1.8, label="previsto (modelo OE)")
ax0.step(tm, r, where="post", color=RED, ls="--", lw=1.3, label="referência")
lo, hi = np.min(r) - 0.25, np.max(r) + 0.25
ax0.set_ylim(lo, hi); ax0.set_ylabel("$v_o$ [V]"); ax0.set_xlabel("tempo [ms]")
ax0.legend(loc="upper right", fontsize=11, ncol=3); ax0.set_title(f"{nome}: ensaio em malha fechada")
ax2 = ax0.twinx(); ax2.plot(tm, u, color=ORANGE, lw=0.9, alpha=0.8); ax2.set_ylabel("duty (laranja)", color=ORANGE)
ax2.tick_params(axis="y", colors=ORANGE); ax2.grid(False)
for j, k in enumerate(kd[:2]):
    ax = fig.add_subplot(gs[1, j]); sl = slice(k - 10, k + 50); tz = (np.arange(sl.start, sl.stop) - k) * Ts * 1e3
    ax.plot(tz, y[sl], "o", ms=4, color="#6C757D", label="medido")
    ax.plot(tz, y_prev[sl], color=NAVY, lw=2.0, label="previsto")
    ax.step(tz, r[sl], where="post", color=RED, ls="--", lw=1.3)
    ax.set_xlabel("tempo após o degrau [ms]"); ax.set_ylabel("$v_o$ [V]")
    ax.set_title("degrau de subida" if r[k] > r[k - 1] else "degrau de descida", fontsize=13); ax.legend(fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, f"imgs/mf_{base}.png"), dpi=160); plt.close(fig)

res = dict(arquivo=os.path.basename(arq), controlador=nome, previsto=met_p,
           ajuste_previsto=float(fit_pct(y, y_prev)), ajuste_previsto_mm5=float(fit_pct(mm5(y)[sl], mm5(y_prev)[sl])),
           erro_regime_alto_V=erro_alto, erro_regime_base_V=erro_baixo,
           ruido_vo_rms_V=ruido, ruido_duty_rms=ruido_u, duty_max_desvio=float(np.max(abs(u - np.mean(u[:90])))),
           degraus=metr, ganho_estatico=float((np.mean(r[500:800]) - np.mean(r[1200:1500])) / (np.mean(u[500:800]) - np.mean(u[1200:1500]))))
json.dump(res, open(os.path.join(HERE, f"resultados_mf_{base}.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
