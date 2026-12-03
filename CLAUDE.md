# CLAUDE.md

`ConversoresCCCC` (criado em 2026-11-25) junta tudo de conversor CC-CC: `Buck/` (saiu de `ConversoresPotencia`, com
histórico), `CC2CC/` (ex-`ControleCC2CC`, com histórico; IC com colaborador externo) e `BuckRST/` (ex-`ControleBuckRST`,
sem histórico, esqueletos de decks). Público no GitHub desde 2026-12-03 (Pages). É o **único** repositório de CC-CC: `ControleBuckRST` (só local) foi
para a Lixeira e `ControleCC2CC` foi excluído do GitHub em 2026-12-03 (histórico preservado aqui); não recriá-los.

- Um único projeto Quarto na raiz: **não criar `_quarto.yml` em subpastas**. Páginas novas entram em `project.render` e no menu.
- **Uma só página índice** (`index.qmd`), seções `#buck`, `#firmware-buck`, `#buck-rst`, `#cc2cc`.
- Tema `TemaRTx.scss` na raiz (não versionado; cópia canônica em `.github`); logos em `imgs/`. Decks de `Buck/<X>/` usam
  `../../TemaRTx.scss`; decks de `BuckRST/NN*/` usam `../../TemaRTx.scss` e `../_comum/`.
- Bibliografia: `Buck/_metadata.yml` e `BuckRST/_metadata.yml` (os caminhos são relativos a cada um).
- Firmware: `Buck/Firmware/` é workspace do CCS; `scripts/empacota_projetos.py` (pre-render) gera `downloads/*.zip`.
- Nunca versionar PDFs de terceiros (`BuckRST/Referencias/`, `Buck/referencias/`).
- Os decks de `BuckRST/` são esqueletos: valores e figuras `a preencher` / `TODO`. `BuckRST/_comum/Referencias.bib` veio do DeePC: podar.

## Firmware e ensaios do Buck (anotações trazidas do CLAUDE.md do ConversoresPotencia, 2026-11-25)

- `Buck/Firmware/` — projetos do CCS do conversor buck da IC (`Buck/`: Vin = 30 V,
  L = 525 µH, C = 41,7 µF, R = 1 Ω, MOSFET + diodo → uma chave só). Outro *workspace* do CCS
  (pasta própria com `.theia/`). Saída da placa por **PWM** (EPWM1A, GPIO0, J4.40), não pelo DAC;
  y no ADCINA3 (J3.26) via divisor `kSensor`; ADC disparado pelo SOCA do ePWM1 (contador = 0).
  Dois structs no `main.c`: `ParametrosConversor` (fPWM, Ts, Vin, uMax, kSensor) e
  `ParametrosDegrau`. `BK01Degrau/`: malha aberta, u = d·Vin; rampa 0→10 V (0,5 s),
  acomodação (0,5 s), onda quadrada 10↔12 V (Tq = 20 ms), fPWM = 20 kHz, Ts = 50 µs,
  grava `uV` (tensão comandada) e `yV` (2000 amostras, `ramgs0`/`ramgs1`).
  `PWM_prbs/` (projeto do aluno, nome interno `Gpio_PWM`, **não renomear arquivos**): registradores
  bitfield, laço por *polling* do ADCINT1, PRBS de 9 bits [9 5 0] com `PRBS_NB` = 4 (Tb = 200 µs),
  Ts = 50 µs, `TAM_EXP` = 2044 (um período), `DadosBuck[3][TAM_EXP]` (t, d, y). Arquivos em
  ISO-8859-1 com CRLF (preservar); caminhos da C2000Ware apontam para `D:\TexasInstruments` (Windows).
  Nota de identificação do buck (`Buck/Ensaios/IdentificacaoBuckPRBS/`, revealjs **sem Jupyter**: código em MATLAB,
  `analise/ident_buck.m` gera as figuras em `imgs/`; números dos slides copiados da saída do
  script): modelo médio G(s) = 1,532e9/(s²+2400s+5,106e7) (entrada d), Ts = 50 µs, PRBS de
  9 bits com Nb = 4, ARX(2,2,2) (atraso extra do CMPA com sombra), ruído de medida σ = 20 mV,
  validação em outro trecho da PRBS e na onda quadrada do BK01. Sem slides de roteiro nem
  divisores de seção. Notação: D = D0 + d, Vo = Vo0 + y (d e y sem til no ARX).
  `BK02IdentificacaoGaN/` (2026-11-12, compila no cl2000, **não testado na placa**): buck no **braço A do
  BOOSTXL-3PHGANINV** (base VSI02): EPWM1A chaveia, chave de baixo aberta (GPIO1 como GPIO em 0; `modoChave` 1 =
  síncrono, EPWM1B com tempo morto), braços B e C desligados (GPIO2–5 em 0). Saída ligada ao borne VB: o sensor de
  tensão da fase B (ADCINB3, filtro de 1,2 kHz) mede v_o; i_L = INA240 da fase A (sempre a amostra do zero). Projeto
  L = 2,2 mH, C = 47 µF, R = 15 Ω, 20 V, D0 = 0,5 ± 0,05 (1 mH/100 µF entrava em descontínua na PRBS). Rampa de
  partida (`tempoRampa`), proteção 1,5 A/15 V, `modo` 0 PRBS (média síncrona) / 1 quadrada / 2 fixa,
  `DadosBuck[8][2044]` (d iL vo Vdc vA | iL vo crus | iL topo). Apresentação `Buck/Ensaios/BuckBracoInversor`
  (`analise/simula_buck.py`: planta chaveada exata, ARX; LS viesado com o ruído, **Steiglitz–McBride** acerta;
  `python3 simula_buck.py dados.csv` analisa o ensaio real). Plano para a IC do Luiz Felipe (ControleCC2CC; 2026-11-18):
  `Buck/Ensaios/ConversoresCCPlacaGaN` — topologias com os 3 braços (um barramento só: T1 buck, T2 boost com V~dc~ como
  saída, T3 intercalado, T4/T5 buck/boost + **carga ativa** no braço B que recicla energia, T6 buck-boost em cascata pelo
  barramento, T7 ponte H/motor CC; buck-boost de 4 chaves, SEPIC e Ćuk não cabem), ideias do inversor (E1–E7, A1–A5)
  levadas ao CC-CC, RST robusto/adaptativo, VRFT, LPV (só faz sentido no boost: zero no SPD de 7 → 1,8 kHz com D e R),
  preditivo, trilha em 5 fases e apostas L1–L4. O plano de IC original previa BOOSTXL-BUCKCONV + DRV83xx.

- Cabeçalhos de tabela do tema ficam em maiúsculas: unidades/math no cabeçalho vão em
  `[...]{style="text-transform:none"}`.
