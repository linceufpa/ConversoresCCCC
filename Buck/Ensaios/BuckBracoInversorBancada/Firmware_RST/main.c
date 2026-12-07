/*
 * main.c - Buck assincrono em MALHA FECHADA com controlador RST
 *          (braco A da BOOSTXL-3PHGANINV + LAUNCHXL-F28379D)
 *
 * Controlador projetado sobre o modelo OE 3-3-2 do ensaio 2 (Testeident_02.csv)
 * por Analise/projeto_controle.py; coeficientes em controle_rst.h (gerado).
 * Leitura de Vo com a calibracao medida (Perifericos_setup.h): Vo = 6,51 Vpino - 1,20.
 *
 * Fluxo:
 *  1) partida suave em malha ABERTA: rampa 0 -> 0,30 (0,2 s) e espera ate 1 s
 *  2) fecha a malha SEM SALTO: estados do controlador = situacao atual,
 *     referencia = vo medido (media); a referencia segue ate VO_REF_BASE com taxa limitada
 *  3) apos 0,5 s em malha fechada: ENSAIO AUTOMATICO gravado em DadosBuck (1500 amostras):
 *       amostra 100: degrau +DEGRAU_ENSAIO ; amostra 800: volta para VO_REF_BASE
 *  4) continua REGULANDO: 'vo_ref' pode ser editado no CCS (limites e taxa maxima)
 *
 * Protecao: Vo > VO_MAX_TRIP desliga o conversor (LED GPIO34). Duty limitado a [DUTY_MIN, DUTY_MAX].
 * Gravacao: DadosBuck[4][TAM_EXP] = [t ; referencia ; duty ; vo]  -> export de 6000 floats em 0xC000.
 */
#include <stdint.h>
#include "Perifericos_setup.h"
#include "controle_rst.h"

// ---------------------------------------------------------------------------
// Ponto de operacao, limites e ensaio
// ---------------------------------------------------------------------------
#define DUTY_NOMINAL     0.300f       // malha aberta antes de fechar a malha
#define DUTY_MIN         0.10f        // saturacao do controlador
#define DUTY_MAX         0.38f
#define VO_REF_BASE      6.30f        // [V] referencia do ensaio automatico
#define DEGRAU_ENSAIO    0.50f        // [V] degrau aplicado no ensaio
#define K_DEGRAU_SOBE    100          // amostra do degrau de subida
#define K_DEGRAU_DESCE   800          // amostra da volta
#define VO_REF_MIN       4.0f         // [V] limites do vo_ref editavel
#define VO_REF_MAX       8.0f
#define SLEW_REF         0.0005f      // [V/amostra] = 10 V/s (mudancas manuais suaves)
#define VO_MAX_TRIP      10.0f        // [V] protecao (volts reais)

#define RAMP_SAMPLES     4000UL       // 0,2 s
#define OPEN_SAMPLES     20000UL      // malha aberta ate 1 s
#define CLOSED_SETTLE    10000UL      // 0,5 s em malha fechada antes do ensaio
#define ALFA_MEDIA       (1.0f / 2000.0f)

// Aloca a matriz na RAM (2837x_RAM_lnk_cpu1.cmd: secao dados_arx em RAMGS)
#pragma DATA_SECTION(DadosBuck, "dados_arx");
float DadosBuck[4][TAM_EXP];   // [0]=t, [1]=referencia, [2]=duty, [3]=Vo

// ---------------------------------------------------------------------------
// Variaveis para o CCS (Expressions)
// ---------------------------------------------------------------------------
volatile uint16_t fase = 0;              // 0 rampa, 1 malha aberta, 2 malha fechada, 3 ensaio, 4 regulando
volatile uint16_t idx = 0;
volatile uint16_t gravacao_concluida = 0;
volatile uint16_t falha_sobretensao = 0;
volatile uint16_t adc_raw = 0;
volatile float v_pino = 0.0f;
volatile float v_carga_real = 0.0f;
volatile float vo_media = 0.0f;
volatile float duty_atual = 0.0f;
volatile float vo_ref = VO_REF_BASE;     // EDITAVEL com o conversor rodando (fase 4)
volatile float ref_atual = 0.0f;         // referencia efetivamente usada (com taxa limitada)
volatile uint16_t tbctr_max = 0;         // tempo de calculo [x10 ns] ate escrever o CMPA

static uint32_t contador = 0;

// ---------------------------------------------------------------------------
// Controlador RST:  S(q^-1) u = T r - R(q^-1) y
//   u_k = ( T r_k - sum_(i=0..NR) R_i y_(k-i) - sum_(i=1..NS) S_i u_sat(k-i) ) / S_0
//   (usa os u SATURADOS do passado: anti-windup)
// ---------------------------------------------------------------------------
static float rst_y[RST_NR + 1];   // rst_y[i] = y(k-i)
static float rst_u[RST_NS];       // rst_u[j] = u_sat(k-1-j)

static void Controle_Inicia(float u0, float y0){
    uint16_t i;
    for(i = 0; i <= RST_NR; i++) rst_y[i] = y0;
    for(i = 0; i < RST_NS; i++)  rst_u[i] = u0;
    // com r = y0: T r - R(1) y0 = 0 e S(1) = 0  ->  u_k = u0 (fechamento sem salto)
}

static float Controle_Passo(float r, float y){
    int16_t i;
    float v, u;

    for(i = RST_NR; i > 0; i--) rst_y[i] = rst_y[i - 1];
    rst_y[0] = y;

    v = RST_T * r;
    for(i = 0; i <= RST_NR; i++) v -= RST_R[i] * rst_y[i];
    for(i = 1; i <= RST_NS; i++) v -= RST_S[i] * rst_u[i - 1];
    u = v / RST_S[0];

    if(u < DUTY_MIN) u = DUTY_MIN;
    if(u > DUTY_MAX) u = DUTY_MAX;

    for(i = RST_NS - 1; i > 0; i--) rst_u[i] = rst_u[i - 1];
    rst_u[0] = u;
    return u;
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

    Gate_Enable(1);                      // buffer de PWM da BOOSTXL-3PHGANINV

    EINT;
    ERTM;

    while(!falha_sobretensao){
        // ---- 1. sincroniza com o ADC (SOCA em TBCTR = 0, 50 us) ----
        while(ADC_VO_REGS.ADCINTFLG.bit.ADCINT1 == 0);
        ADC_VO_REGS.ADCINTFLGCLR.bit.ADCINT1 = 1;

        adc_raw = ADC_VO_RESULT.ADCRESULT0;
        v_pino = ((float)adc_raw * VREF_ADC) * (1.0f / MAX_ADC_VAL);
        v_carga_real = CAL_GANHO * v_pino + CAL_OFFSET;
        vo_media += ALFA_MEDIA * (v_carga_real - vo_media);

        if(v_carga_real > VO_MAX_TRIP){
            falha_sobretensao = 1;
            break;
        }

        // ---- 2. lei de controle / malha aberta ----
        if(contador < RAMP_SAMPLES){
            fase = 0;
            duty_atual = DUTY_NOMINAL * ((float)contador / (float)RAMP_SAMPLES);
        }
        else if(contador < OPEN_SAMPLES){
            fase = 1;
            duty_atual = DUTY_NOMINAL;
        }
        else {
            if(contador == OPEN_SAMPLES){
                // fecha a malha sem salto: estados = situacao atual
                ref_atual = vo_media;
                Controle_Inicia(duty_atual, vo_media);
            }

            // referencia: ensaio automatico (degraus exatos) ou vo_ref com taxa limitada
            float alvo;
            uint16_t gravando = (contador >= OPEN_SAMPLES + CLOSED_SETTLE) && !gravacao_concluida;
            if(gravando){
                fase = 3;
                ref_atual = (idx >= K_DEGRAU_SOBE && idx < K_DEGRAU_DESCE) ? (VO_REF_BASE + DEGRAU_ENSAIO) : VO_REF_BASE;
            } else {
                fase = gravacao_concluida ? 4 : 2;
                alvo = gravacao_concluida ? vo_ref : VO_REF_BASE;
                if(alvo < VO_REF_MIN) alvo = VO_REF_MIN;
                if(alvo > VO_REF_MAX) alvo = VO_REF_MAX;
                if(alvo > ref_atual + SLEW_REF)      ref_atual += SLEW_REF;
                else if(alvo < ref_atual - SLEW_REF) ref_atual -= SLEW_REF;
                else                                 ref_atual  = alvo;
            }

            duty_atual = Controle_Passo(ref_atual, v_carga_real);
        }

        // ---- 3. aplica o duty (CMPA em sombra: vale no proximo periodo) ----
        EPwm1Regs.CMPA.bit.CMPA = (uint16_t)(duty_atual * (float)PWM_TBPRD);
        {
            uint16_t t = EPwm1Regs.TBCTR;      // contador ainda subindo: t = tempo desde o ADC
            if(EPwm1Regs.TBSTS.bit.CTRDIR == 1 && t > tbctr_max) tbctr_max = t;
        }

        // ---- 4. gravacao do ensaio (depois do CMPA) ----
        if(fase == 3){
            DadosBuck[0][idx] = (float)idx * TS_SEC;
            DadosBuck[1][idx] = ref_atual;
            DadosBuck[2][idx] = duty_atual;
            DadosBuck[3][idx] = v_carga_real;
            idx++;
            if(idx >= TAM_EXP) gravacao_concluida = 1;
        }

        if(contador < 0xFFFFFFF0UL) contador++;
    }

    // ---- falha: desliga o conversor ----
    Gate_Enable(0);
    EPwm1Regs.CMPA.bit.CMPA = 0;
#if LED_FALHA_ATIVO_BAIXO
    GpioDataRegs.GPBCLEAR.bit.GPIO34 = 1;
#else
    GpioDataRegs.GPBSET.bit.GPIO34 = 1;
#endif
    while(1){ }
}
