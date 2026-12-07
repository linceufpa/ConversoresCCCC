"""
Compara os ensaios REAIS em malha fechada do PI e do RST (firmwares Buck_PI e Buck_RST).
- previsao com o modelo OE de projeto (ganho 29,7) e com o ganho da planta corrigido
  pelo ensaio (Delta r / Delta d em regime)
- figura PI x RST medidos (zoom nos degraus) e tabela-resumo

Uso:  python3 -I Analise/compara_mf.py dados/dados_pi.csv dados/dados_rst.csv
Saidas: imgs/mf_comparacao.png, Analise/resultados_mf_comparacao.json
"""
import os, sys, json, io, contextlib, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buck_lib import *
from buck_lib import HERE, ROOT

arqs = {"PI": sys.argv[1], "RST": sys.argv[2]}
spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "projeto_controle.py"))
with contextlib.redirect_stdout(io.StringIO()):
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
g_oe = float(np.sum(pc.B0) / np.sum(pc.A0))

def le(arq):
    v = np.loadtxt(arq, skiprows=1); n = len(v) // 4
    return v[:n], v[n:2 * n], v[2 * n:3 * n], v[3 * n:]

res, dados = {}, {}
for nome, arq in arqs.items():
    t, r, u, y = le(arq)
    S_, R_, T_ = pc.ctrl[nome]
    pc.y0, pc.u0 = float(np.mean(y[:90])), float(np.mean(u[:90]))
    ganho = float((np.mean(r[500:800]) - np.mean(r[1200:1500])) / (np.mean(u[500:800]) - np.mean(u[1200:1500])))
    yp, up = pc.sim_mf(pc.A0, pc.B0, S_, R_, T_, r, quant=False)                       # modelo de projeto
    yg, ug = pc.sim_mf(pc.A0, pc.B0 * ganho / g_oe, S_, R_, T_, r, quant=False)        # ganho corrigido
    res[nome] = dict(arquivo=os.path.basename(arq), duty_base=float(np.mean(u[1200:1500])),
                     duty_alto=float(np.mean(u[500:800])), ganho_ensaio=ganho, ganho_oe=g_oe,
                     ajuste_modelo=float(fit_pct(y, yp)), ajuste_ganho_corrigido=float(fit_pct(y, yg)),
                     duty_desvio_max_medido=float(np.max(abs(u - np.mean(u[:90])))),
                     duty_desvio_max_previsto=float(np.max(abs(up - np.mean(up[:90])))),
                     duty_desvio_max_corrigido=float(np.max(abs(ug - np.mean(ug[:90])))))
    dados[nome] = (t, r, u, y, yp, yg)
    print(nome, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res[nome].items()})

# Vs equivalente (modelo medio com as perdas medidas: Vo = k[d(Vs+VF) - VF], k = 0,863, VF = 2,44)
cal = json.load(open(os.path.join(HERE, "calibracao.json")))
k_, VF_ = cal["k"], cal["VF"]
for nome in res:
    d0 = res[nome]["duty_base"]
    res[nome]["Vs_equivalente"] = float((6.30 / k_ + VF_) / d0 - VF_)
    print(nome, "Vs equivalente pelo duty em 6,3 V: %.1f V" % res[nome]["Vs_equivalente"])

# figura: medido PI x RST nos dois degraus (desvio em relacao ao patamar anterior)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
cores = {"PI": ORANGE, "RST": NAVY}
for j, (k, titulo) in enumerate(((100, "degrau de subida (+0,5 V)"), (800, "degrau de descida (−0,5 V)"))):
    sl = slice(k - 10, k + 50); tz = (np.arange(sl.start, sl.stop) - k) * Ts * 1e3
    for nome, (t, r, u, y, yp, yg) in dados.items():
        ax[j].plot(tz, y[sl], "o", ms=4, color=cores[nome], alpha=0.75, label=f"{nome} medido")
        ax[j].plot(tz, yp[sl], "-", lw=1.8, color=cores[nome], label=f"{nome} previsto")
    r_ = dados["PI"][1]
    ax[j].step(tz, r_[sl], where="post", color=RED, ls="--", lw=1.3, label="referência")
    ax[j].set_title(titulo, fontsize=13); ax[j].set_xlabel("tempo após o degrau [ms]"); ax[j].set_ylabel("$v_o$ [V]")
ax[0].legend(fontsize=10, loc="lower right")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "imgs/mf_comparacao.png"), dpi=160); plt.close(fig)

json.dump(res, open(os.path.join(HERE, "resultados_mf_comparacao.json"), "w"), indent=1)
