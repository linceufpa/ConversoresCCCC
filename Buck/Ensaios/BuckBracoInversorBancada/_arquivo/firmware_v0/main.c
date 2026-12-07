/*
 * main.c - Identificacao PRBS em torno de duty = 30% (BOOSTXL-3PHGANINV)
 *
 * Fluxo:
 *  1) 30 s com duty fixo em 30% (estabilizacao)
 *  2) coleta de TAM_EXP amostras com PRBS 25% / 35% (+/- 5% em torno de 30%)
 *  3) ao terminar: desliga o buffer de PWM, salva o CSV no PC (CIO do CCS)
 *     e fica parado em while(1)
 */
#include <stdint.h>
#include <stdio.h>
#include "Perifericos_setup.h"

// ---------------------------------------------------------------------------
// Salvamento em CSV (via C I/O do Code Composer, grava no disco do PC)
// Use barras normais "/" no caminho. A pasta precisa existir.
// ---------------------------------------------------------------------------
#define SALVAR_CSV   0
#define CSV_PATH     "D:/TexasInstruments/Workspaco/Buckassincrono/prbs_buck_d30.csv"

// Aloca a matriz na RAM (requer 2837x_RAM_lnk_cpu1.cmd)
#pragma DATA_SECTION(DadosBuck, "dados_arx");
float DadosBuck[3][TAM_EXP];   // [0]=tempo, [1]=duty, [2]=Vo

volatile uint16_t idx = 0;
volatile uint16_t gravacao_concluida = 0;
volatile uint16_t csv_status = 0;     // 0 = nao salvou, 1 = OK, 2 = erro ao abrir arquivo

volatile uint16_t adc_raw = 0;
volatile float v_pino = 0.0f;
volatile float v_carga_real = 0.0f;

// Ponto de operacao e amplitude do PRBS para 9V na carga
#define DUTY_NOMINAL    0.451f        // CMPA = 1128
#define PRBS_DUTY_LOW   0.400f        // CMPA = 1000
#define PRBS_DUTY_HIGH  0.500f        // CMPA = 1250

#define SAMPLES_STABILIZE  600000UL   // 30 s a 50 us por amostra
#define PRBS_DIVISOR 5 // ou 8 (Tb = 250 us a 400 us)                                      // 2, 3, 4... = bit mais longo (Tb = N * 50 us)

volatile float duty_atual = DUTY_NOMINAL;

static uint16_t lfsr = 0x03FF;
static uint32_t settle_counter = 0;
static uint16_t prbs_prescaler = 0;

// Gerador PRBS (polinomio [10 7 0])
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

    while(!gravacao_concluida){
        // Sincroniza com o disparo do ADC (50 us)
        while(ADC_VO_REGS.ADCINTFLG.bit.ADCINT1 == 0);
        ADC_VO_REGS.ADCINTFLGCLR.bit.ADCINT1 = 1;

        adc_raw = ADC_VO_RESULT.ADCRESULT0;
        v_pino = ((float)adc_raw * VREF_ADC) * (1.0f / MAX_ADC_VAL);
        v_carga_real = v_pino * FATOR_DIVISOR;

        if(settle_counter < SAMPLES_STABILIZE){
            // Estabilizacao em 30%
            settle_counter++;
            duty_atual = DUTY_NOMINAL;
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
            }
        }

        EPwm1Regs.CMPA.bit.CMPA = (uint16_t)(duty_atual * 2500.0f);
    }

    // ---- Coleta terminada: desliga o conversor antes de qualquer pausa/CIO ----
    Gate_Enable(0);
    EPwm1Regs.CMPA.bit.CMPA = 0;

#if SALVAR_CSV
    Salvar_CSV();
#endif

    while(1){
        // fim: converter desligado, dados em DadosBuck e (se SALVAR_CSV) no arquivo
    }
}
