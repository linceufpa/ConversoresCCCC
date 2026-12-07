# Firmware PI — buck em malha fechada (braço A, BOOSTXL-3PHGANINV)

Controlador **PI discreto** projetado sobre o modelo OE 3‑3‑2 do ensaio 2 (`Testeident_02.csv`).
- Lei (forma incremental, anti-windup pela saturação): `u_k = u_(k-1) + Q0·e_k + Q1·e_(k-1)`, `e = vo_ref − vo`
- Kp = 0.006, Ki = 126.2 s⁻¹ (Ts = 50 µs)
- No modelo: MF = 60°, MG = 10.9 dB, margem de módulo = 0.60, margem de atraso = 3.1 Ts
- Previsto para degrau de +0,5 V: subida 0.2 ms, sobressinal 0.5 %, acomodação (5 %) 1.0 ms

## Importar no CCS (recomendado)
1. Descompacte o zip numa pasta **fixa** (os includes apontam para `c2000ware/` dentro dela; não apague depois).
2. CCS: **Project → Import CCS Projects…** → *Select search-directory* → escolha a pasta `Firmware_PI` → marque **Buck_PI** → **Finish**.
3. Build (martelo). O projeto já vem com: includes, `CPU1` e `_LAUNCHXL_F28379D`, fontes da TI, `2837x_RAM_lnk_cpu1.cmd` + `F2837xD_Headers_nonBIOS_cpu1.cmd`, e o emulador **XDS100v2** em `targetConfigs/`.
4. Debug (inseto verde) para carregar e rodar.

Se já existir um projeto com o nome **Buck_PI** no workspace, apague ou renomeie antes de importar.

## Fluxo (automático)
1. **Partida em malha aberta:** rampa 0 → 0,30 em 0,2 s, mantida até 1 s (`fase` 0 e 1).
2. **Fecha a malha sem salto** (`fase` 2): a referência começa no Vo medido e vai até 6,30 V a 10 V/s.
3. **Ensaio automático gravado** (`fase` 3, 75 ms): degrau de +0,5 V na amostra 100 e volta na 800.
4. **Continua regulando** (`fase` 4): `vo_ref` pode ser editado no CCS com o conversor rodando (limites 4–8 V, taxa de 10 V/s).

## O que observar no CCS (Expressions + Continuous Refresh)
`fase`, `gravacao_concluida`, `falha_sobretensao`, `vo_media`, `ref_atual`, `vo_ref`, `duty_atual`, `tbctr_max`.
- `tbctr_max` é o tempo de cálculo até escrever o CMPA, em unidades de 10 ns. Precisa ficar bem abaixo de 2500 (25 µs).
- Com o regime estabelecido, confira `vo_media` contra o multímetro. O integrador zera o erro da **leitura do ADC**: se a calibração tiver offset, o multímetro pode marcar ~0,2 V diferente de `vo_ref`.

## Exportar o ensaio
Depois de `gravacao_concluida = 1`: Memory Browser → Save Memory a partir de **0xC000**, **6000** valores, formato float
(`DadosBuck[4][1500]` = t, referência, duty, Vo). Pausar o CPU é seguro: o ePWM está em *free run* e continua no último duty.

Avaliação (medido × previsto pelo modelo OE):
```
python3 -I Analise/avalia_controle.py <arquivo> PI
```

## Segurança
- Duty limitado a [0,10; 0,38]; proteção desliga se Vo > 10 V (volts reais, calibração medida). LED GPIO34 indica falha.
- Com o CPU pausado, a proteção não atua.

## Projeto no CCS
Use o `.projectspec` (acima). Headers e fontes da TI necessários estão em `c2000ware/` (copiados do C2000Ware 26.01). O `controle_pi.h` é **gerado** por `Analise/projeto_controle.py`.
