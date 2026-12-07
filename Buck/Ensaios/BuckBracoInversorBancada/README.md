# Buck num braço do inversor GaN: bancada (ex-EnsaiosBuck)

> Incorporado ao `ConversoresCCCC` em 2026-12-06 (antes pasta solta `~/GitRTx/EnsaiosBuck`, sem git). É a etapa
> de bancada de `../BuckBracoInversor/` (simulação). Saídas renderizadas (`*.html`, `*_files/`) não são versionadas;
> de `_arquivo/zips/` ficou só o `FirmwareBuck_v2_medicao.zip` (os demais eram idênticos às pastas `Firmware*/`).

Identificação (PRBS, ARX/OE) e controle (PI, RST) do conversor buck assíncrono no
LAUNCHXL-F28379D + BOOSTXL-3PHGANINV (braço A).

## Estrutura

| Pasta / arquivo | Conteúdo |
|---|---|
| `Apresentacao.qmd` | Deck: modelagem, identificação (simulada e real), firmware de ensaio |
| `Apresentacao_PI.qmd`, `Apresentacao_RST.qmd` | Decks do projeto de cada controlador |
| `Apresentacao_Resultados.qmd` | Deck-resumo: resultados de bancada PI × RST |
| `Relatorio_Identificacao_Controle.qmd` | Relatório completo (PDF) |
| `Relatorio_Discrepancia_Modelo.qmd` | Relatório: discrepância modelo físico × medido |
| `Plano_Publicacao.qmd` | Plano de artigo |
| `Artigos/` | **Movidos** para `~/GitRTx/Artigos2027/BUCK1–BUCK4` (ver `Artigos/README.md`) |
| `*.html`, `*_files/`, `*.pdf` | Saídas renderizadas (regeneráveis com `quarto render`) |
| `dados/` | Ensaios de bancada: `Testeident.csv` (ensaio 1), `Testeident_02.csv` (ensaio 2, calibrado), `dados_pi.csv`, `dados_rst.csv` |
| `Analise/` | Scripts Python/MATLAB e resultados `.json` (ver abaixo) |
| `imgs/` | Figuras (geradas pelos scripts + logos/diagramas) |
| `Firmware/` | Firmware de identificação PRBS (v3, leitura calibrada) |
| `Firmware_PI/`, `Firmware_RST/` | Projetos CCS de malha fechada (importáveis, `c2000ware/` incluso) |
| `_extensions/rtx`, `_encerramento-rtx.qmd`, `apa.csl` | Tema Nova/RTx do Quarto |
| `scripts/` | `exportar-pdf.sh` (deck → PDF via Chrome), estilo matplotlib |
| `_arquivo/` | Versões antigas e zips (ver `_arquivo/LEIAME.md`) |

## Fluxo da análise (rodar desta pasta)

```sh
python3 -I Analise/ident_real.py dados/Testeident_02.csv   # identificação ARX/OE
python3 -I Analise/calibracao.py                           # curva estática / calibração
python3 -I Analise/projeto_controle.py                     # PI e RST → Firmware_*/controle_*.h
python3 -I Analise/avalia_controle.py dados/dados_pi.csv PI
python3 -I Analise/avalia_controle.py dados/dados_rst.csv RST
python3 -I Analise/compara_mf.py dados/dados_pi.csv dados/dados_rst.csv
python3 -I Analise/discrepancia.py
python3 -I Analise/relatorio_figuras.py; python3 -I Analise/plano_figuras.py
python3 -I Analise/artigos_sim.py                          # SPC com dados reais (A3), LPV substituta (A2)
```

Os `.qmd` e o `exportar-pdf.sh` ficam na raiz de propósito: o tema em `_extensions/`
e os caminhos `imgs/` são resolvidos a partir dela.
