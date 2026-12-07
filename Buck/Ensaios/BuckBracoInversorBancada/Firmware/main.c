/*
 * main.c - Identificacao PRBS do buck assincrono em torno de d = 30 %
 *          (braco A da BOOSTXL-3PHGANINV + LAUNCHXL-F28379D)
 *
 * Planta: Vs = 30 V, L = 470 uH, C = 41,67 uF, R = 10 ohm, Fs = 20 kHz
 * Entrada do modelo: razao ciclica d.  Saida: Vo medida no ADCINA3.
 *
 * MODO_ENSAIO (escolha abaixo):
 *  0 = IDENTIFICACAO: PRBS, grava DadosBuck e desliga (fluxo 1-4 abaixo)
 *  1 = MEDICAO CONTINUA: rampa ate DUTY_NOMINAL e fica LIGADO indefinidamente.
 *      O duty segue 'duty_manual', que pode ser editado no CCS (Expressions)
 *      com o conversor rodando (limite DUTY_MAX_MANUAL e variacao suave).
 *      Use para medir Vs e Vo com multimetro e comparar com 'vo_media'.
 *
 * Fluxo do modo 0:
 *  1) partida suave: rampa linear de 0 ate DUTY_NOMINAL (RAMP_SAMPLES)
 *  2) estabilizacao em d = 30 % ate completar SAMPLES_STABILIZE
 *  3) coleta de TAM_EXP amostras com PRBS d = 30 % +/- PRBS_AMP
 *  4) ao terminar: desliga o buffer de PWM, salva o CSV no PC (CIO do CCS,
 *     opcional) e fica parado em while(1)
 *
 * Protecao: se Vo passar de VO_MAX_TRIP o conversor e desligado (LED GPIO34).
 *
 * Convencao dos dados (para o ARX): DadosBuck[1][k] e o duty ESCRITO apos a
 * amostra k (DadosBuck[2][k]). Ele so aparece em Vo a partir da amostra k+2,
 * entao use nk = 2 na identificacao.
 */
#include <stdint.h>
#include <stdio.h>
#include "Perifericos_setup.h"

// ---------------------------------------------------------------------------
// Modo do ensaio: 0 = identificacao PRBS ; 1 = medicao continua (fica ligado)
// ---------------------------------------------------------------------------
#define MODO_ENSAIO  1

// ---------------------------------------------------------------------------
// Salvamento em CSV (via C I/O do Code Composer, grava no disco do PC)
// Use barras normais "/" no caminho. A pasta precisa existir.
// ---------------------------------------------------------------------------
#define SALVAR_CSV   0
#define CSV_PATH     "D:/TexasInstruments/Workspaco/Buckassincrono/prbs_buck_d30.csv"

// Aloca a matriz na RAM (requer 2837x_RAM_lnk_cpu1.cmd desta pasta)
#pragma DATA_SECTION(DadosBuck, "dados_arx");
float DadosBuck[3][TAM_EXP];   // [0]=tempo, [1]=duty, [2]=Vo

volatile uint16_t idx = 0;
volatile uint16_t gravacao_concluida = 0;
volatile uint16_t falha_sobretensao = 0;
volatile uint16_t csv_status = 0;     // 0 = nao salvou, 1 = OK, 2 = erro ao abrir arquivo

volatile uint16_t adc_raw = 0;
volatile float v_pino = 0.0f;
volatile float v_carga_real = 0.0f;

// Medias (filtro de 1a ordem, constante de tempo ~0,1 s): leitura estavel para
// comparar com o multimetro. Veja no CCS: Expressions + Continuous Refresh.
#define ALFA_MEDIA  (1.0f / 2000.0f)
volatile float vo_media = 0.0f;       // [V] Vo medido pelo ADC (media)
volatile float pino_media = 0.0f;     // [V] tensao no pino ADCINA3 (media)
volatile float adc_media = 0.0f;      // codigo do ADC (media)

// ---------------------------------------------------------------------------
// Ponto de operacao e PRBS
//   Vs = 30 V, d = 0,30  ->  Vo ~ 9 V (ideal); ~7,3 V com a queda do GaN
//   PRBS_AMP: +/-0,02 (CMPA = 625 / 875 em torno de 750). Amplitudes maiores
//   (ex.: 0,05) levam o buck assincrono a DCM nos transitorios (iL = 0).
// ---------------------------------------------------------------------------
#define DUTY_NOMINAL    0.300f        // CMPA = 750
#define PRBS_AMP        0.020f
#define PRBS_DUTY_LOW   (DUTY_NOMINAL - PRBS_AMP)
#define PRBS_DUTY_HIGH  (DUTY_NOMINAL + PRBS_AMP)

#define RAMP_SAMPLES       4000UL     // 0,2 s de partida suave (50 us/amostra)
#define SAMPLES_STABILIZE  40000UL    // 2 s ate comecar o PRBS (inclui a rampa)
#define PRBS_DIVISOR       5          // bit = 5 amostras (Tb = 250 us); 3..8 testar

// Protecao em volts REAIS (calibracao medida). Curva estatica medida:
//   Vo = 28,0*d - 2,11  ->  d = 0,30: 6,3 V ; d = 0,33: ~7,1 V ; picos do PRBS ~7,5 V
#define VO_MAX_TRIP        10.0f      // [V] desliga se Vo passar disso (pino ~1,72 V)

// Modo 1 (medicao continua)
#define DUTY_MAX_MANUAL    0.33f      // limite do duty_manual (Vo real ~7,1 V em 0,33)
#define PASSO_MAX          (DUTY_NOMINAL / (float)RAMP_SAMPLES)   // variacao maxima por periodo
volatile float duty_manual = DUTY_NOMINAL;   // edite no CCS com o conversor ligado

volatile float duty_atual = 0.0f;

static uint16_t lfsr = 0x03FF;        // semente do PRBS
static uint32_t settle_counter = 0;
static uint16_t prbs_prescaler = 0;

// Gerador PRBS (polinomio [10 7 0], periodo 1023 bits)
static inline float Gerar_Proximo_PRBS(void) {
    uint16_t bit10 = (lfsr >> 9) & 0x0001;
    uint16_t bit7  = (lfsr >> 6) & 0x0001;
    uint16_t feedback = bit10 ^ bit7;

    lfsr = ((lfsr << 1) | feedback) & 0x03FF;

    return (feedback != 0) ? PRBS_DUTY_HIGH : PRBS_DUTY_LOW;
}

// Grava DadosBuck em CSV no PC: colunas t_s, duty, vo_V
static void Salvar_CSV(void){
    uint16_t i;
    FILE *f = fopen(CSV_PATH, "w");

    if(f == NULL){
        csv_status = 2;
        return;
    }

    fprintf(f, "t_s,duty,vo_V\n");
    for(i = 0; i < TAM_EXP; i++){
        fprintf(f, "%.6f,%.4f,%.5f\n",
                DadosBuck[0][i], DadosBuck[1][i], DadosBuck[2][i]);
    }
    fclose(f);
    csv_status = 1;
}

int main(void){

    InitSysCtrl();
    DINT;
    InitPieCtrl();
    IER = 0x0000;
    IFR = 0x0000;
    InitPieVectTable();

    Setup_GPIO();
    Setup_ADC();
    Setup_ePWM();

    // Habilita os drivers de porta da placa BOOSTXL-3PHGANINV
    Gate_Enable(1);

    EINT;
    ERTM;

    while(!falha_sobretensao){
        // Sincroniza com o disparo do ADC (50 us, SOCA em TBCTR = 0)
        while(ADC_VO_REGS.ADCINTFLG.bit.ADCINT1 == 0);
        ADC_VO_REGS.ADCINTFLGCLR.bit.ADCINT1 = 1;

        adc_raw = ADC_VO_RESULT.ADCRESULT0;
        v_pino = ((float)adc_raw * VREF_ADC) * (1.0f / MAX_ADC_VAL);
        v_carga_real = CAL_GANHO * v_pino + CAL_OFFSET;   // calibracao medida (ver .h)

        adc_media  += ALFA_MEDIA * ((float)adc_raw - adc_media);
        pino_media += ALFA_MEDIA * (v_pino - pino_media);
        vo_media   += ALFA_MEDIA * (v_carga_real - vo_media);

        if(v_carga_real > VO_MAX_TRIP){
            falha_sobretensao = 1;
            break;
        }

        if(settle_counter < RAMP_SAMPLES){
            // Partida suave: rampa 0 -> DUTY_NOMINAL
            duty_atual = DUTY_NOMINAL * ((float)settle_counter / (float)RAMP_SAMPLES);
            settle_counter++;
        }
#if MODO_ENSAIO == 0
        else if(settle_counter < SAMPLES_STABILIZE){
            // Estabilizacao em d = 30 %
            duty_atual = DUTY_NOMINAL;
            settle_counter++;
        }
        else {
            // PRBS + coleta
            if(prbs_prescaler == 0){
                duty_atual = Gerar_Proximo_PRBS();
                prbs_prescaler = PRBS_DIVISOR - 1;
            } else {
                prbs_prescaler--;
            }

            DadosBuck[0][idx] = (float)idx * TS_SEC;
            DadosBuck[1][idx] = duty_atual;
            DadosBuck[2][idx] = v_carga_real;
            idx++;

            if(idx >= TAM_EXP){
                gravacao_concluida = 1;
                break;
            }
        }
#else
        else {
            // Medicao continua: segue duty_manual com limite e variacao suave
            float alvo = duty_manual;
            if(alvo < 0.0f) alvo = 0.0f;
            if(alvo > DUTY_MAX_MANUAL) alvo = DUTY_MAX_MANUAL;

            if(alvo > duty_atual + PASSO_MAX)      duty_atual += PASSO_MAX;
            else if(alvo < duty_atual - PASSO_MAX) duty_atual -= PASSO_MAX;
            else                                   duty_atual  = alvo;
        }
#endif

        // d = CMPA / TBPRD (carrega em TBCTR = 0 -> vale no proximo periodo)
        EPwm1Regs.CMPA.bit.CMPA = (uint16_t)(duty_atual * (float)PWM_TBPRD);
    }

    // ---- Fim (coleta ou falha): desliga o conversor antes de qualquer CIO ----
    Gate_Enable(0);
    EPwm1Regs.CMPA.bit.CMPA = 0;

    if(falha_sobretensao){
#if LED_FALHA_ATIVO_BAIXO
        GpioDataRegs.GPBCLEAR.bit.GPIO34 = 1;   // acende o LED de falha
#else
        GpioDataRegs.GPBSET.bit.GPIO34 = 1;
#endif
    }

#if SALVAR_CSV && (MODO_ENSAIO == 0)
    if(!falha_sobretensao){
        Salvar_CSV();
    }
#endif

    while(1){
        // fim: converter desligado, dados em DadosBuck e (se SALVAR_CSV) no arquivo
    }
}
