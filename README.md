# ConversoresCCCC

Modelagem, identificação e controle de conversores CC-CC (Buck, Boost, Buck-Boost) na plataforma
LAUNCHXL-F28379D — Prof. Dr. Raphael Teixeira (UFPA, Campus de Tucuruí).
Site (quando publicado): <https://linceufpa.github.io/ConversoresCCCC/>.

Reúne, desde 2026-11-25, três fontes, com o histórico de commits de `Buck/` e `CC2CC/`:

| Pasta | Conteúdo | Origem |
|---|---|---|
| `Buck/` | IC do Kauã: modelagem, fonte controlada, ensaios, firmware (CCS), plano para a placa GaN | `ConversoresPotencia/Buck` |
| `BuckRST/` | trilha de apresentações 00–06: modelo médio → ARX → PI → RST | `ControleBuckRST` |
| `CC2CC/` | IC do Luiz: plano, etapas, trabalho motor-gerador | `ControleCC2CC` |

```bash
sh ~/GitRTx/.github/scripts/atualizar-tema.sh   # baixa o tema
quarto preview
```
