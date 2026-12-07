# Firmware — identificação PRBS do buck assíncrono (braço A, BOOSTXL-3PHGANINV)

LaunchPad LAUNCHXL-F28379D (CPU1), BoosterPack no site 1. Base: `main.c` e `Perifericos_setup.*` da pasta pai.

## Montar o projeto no CCS
1. Novo projeto: TMS320F28379D, CPU1, configuração **RAM** (`--ram_model`).
2. Adicionar: `main.c`, `Perifericos_setup.c/.h`, `F2837xD_Adc.c`, `2837x_RAM_lnk_cpu1.cmd` (define a seção `dados_arx`) e o `F2837xD_Headers_nonBIOS_cpu1.cmd` do C2000Ware.
3. Defines: `CPU1`, `_LAUNCHXL_F28379D`; includes do C2000Ware `device_support/f2837xd/{headers,common}/include`.
4. `targetConfigs/TMS320F28379D.ccxml` = configuração de alvo usada nos outros projetos.

Verificado fora do CCS com `cl2000` 25.11.1 (compila e liga; `dados_arx` = 0x2328 palavras em RAMGS).

## Modos (`MODO_ENSAIO` no `main.c`)
- **0 = identificação:** rampa, 2 s em d = 0,30, PRBS de 1500 amostras, desliga e para.
- **1 = medição contínua (padrão atual):** rampa até d = 0,30 e **fica ligado**. Para medir com multímetro:
  1. CCS: Expressions com `vo_media`, `pino_media`, `adc_media`, `duty_atual`, `duty_manual`, `falha_sobretensao`.
  2. Ligar **Continuous Refresh** no Expressions. Se não atualizar com o alvo rodando, ativar o modo real-time (Run → Enable Silicon Real-time Mode).
  3. Comparar o multímetro no capacitor de saída com `vo_media`, e no pino ADCINA3 com `pino_media`.
  4. Para a curva estática, editar `duty_manual` com o conversor rodando (limite 0,33, variação suave).
- O ePWM está em **free run** na emulação: pausar o CPU não congela a chave superior fechada, o PWM segue no último duty (mas a proteção de sobretensão não age enquanto o CPU está pausado).

## Parâmetros (em `Perifericos_setup.h` e `main.c`)
- **Calibração medida (25/11/2026):** `Vo = 6,510·Vpino − 1,204` (`CAL_GANHO`, `CAL_OFFSET`). O `FATOR_DIVISOR = 10` nominal não confere com a placa.
- `VO_MAX_TRIP = 10 V`, já em volts reais.
- `DUTY_NOMINAL = 0.30`, `PRBS_AMP = 0.02` (±0,05 leva o buck assíncrono a DCM em ~24 % dos períodos).
- `SAMPLES_STABILIZE`, `RAMP_SAMPLES`, `PRBS_DIVISOR`.
- `SALVAR_CSV 1` grava `prbs_buck_d30.csv` (t_s, duty, vo_V) no PC via CIO.

## Dados
`DadosBuck[1][k]` é o duty escrito **após** a amostra k; ele só aparece em Vo a partir de k+2 ⇒ **nk = 2** no ARX.

## LED de falha
`LED_FALHA_ATIVO_BAIXO` (em `Perifericos_setup.h`) assume LED aceso com nível baixo em GPIO34; confirme no esquemático da LaunchPad.

## Onde salvar o CSV
O firmware grava em `CSV_PATH` (`D:/...`, ajuste no `main.c`). Copie o arquivo para `../Analise/prbs_buck_d30.csv`; o `ident_arx.m` deve rodar de dentro de `Analise/`. As tabelas do deck (`Apresentacao.qmd`) são da simulação e precisam ser atualizadas à mão após o ensaio real.
