/*
 * Perifericos_setup.c
 * Buck assincrono no braco A: high-side chaveando no EPWM1A, low-side OFF
 * BOOSTXL-3PHGANINV + LAUNCHXL-F28379D (CPU1), BoosterPack no site 1 (J1-J4)
 */
#include "Perifericos_setup.h"

void Setup_GPIO(void){
    EALLOW;

    // --- 0. EN do buffer de PWM (GPIO124): PRIMEIRO em nivel ALTO = DESABILITADO
    // A placa mantem o buffer desabilitado por pull-up. Para habilitar, o
    // C2000 precisa puxar este pino para NIVEL BAIXO (Gate_Enable(1)).
    GpioDataRegs.GPDSET.bit.GPIO124 = 1;
    GpioCtrlRegs.GPDGMUX2.bit.GPIO124 = 0;
    GpioCtrlRegs.GPDMUX2.bit.GPIO124 = 0;   // GPIO
    GpioCtrlRegs.GPDDIR.bit.GPIO124 = 1;    // saida

    // --- 1. LEDs de diagnostico (GPIO31 e GPIO34)
    GpioCtrlRegs.GPAGMUX2.bit.GPIO31 = 0;
    GpioCtrlRegs.GPAMUX2.bit.GPIO31 = 0;
    GpioCtrlRegs.GPBGMUX1.bit.GPIO34 = 0;
    GpioCtrlRegs.GPBMUX1.bit.GPIO34 = 0;

    GpioCtrlRegs.GPAPUD.bit.GPIO31 = 1;
    GpioCtrlRegs.GPBPUD.bit.GPIO34 = 1;
    // LED de falha (GPIO34) comeca APAGADO
#if LED_FALHA_ATIVO_BAIXO
    GpioDataRegs.GPBSET.bit.GPIO34 = 1;
#else
    GpioDataRegs.GPBCLEAR.bit.GPIO34 = 1;
#endif
    GpioCtrlRegs.GPADIR.bit.GPIO31 = 1;
    GpioCtrlRegs.GPBDIR.bit.GPIO34 = 1;

    GpioCtrlRegs.GPACSEL4.bit.GPIO31 = GPIO_MUX_CPU1;
    GpioCtrlRegs.GPBCSEL1.bit.GPIO34 = GPIO_MUX_CPU1;

    // --- 2. High-side (fase A): GPIO0 / EPWM1A
    GpioCtrlRegs.GPAGMUX1.bit.GPIO0 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO0 = 1;     // MUX 1 = ePWM1A
    GpioCtrlRegs.GPAPUD.bit.GPIO0 = 1;

    // --- 3. Low-side (fase A): GPIO1 em nivel BAIXO (buck assincrono)
    // O diodo de roda livre e a conducao reversa do GaN (queda ~2-3 V).
    GpioDataRegs.GPACLEAR.bit.GPIO1 = 1;
    GpioCtrlRegs.GPAGMUX1.bit.GPIO1 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO1 = 0;
    GpioCtrlRegs.GPADIR.bit.GPIO1 = 1;

    // --- 4. Fases B e C (GPIO2..GPIO5): entradas em nivel BAIXO
    // Evita entrada flutuante nos LMG5200 das fases nao usadas.
    GpioDataRegs.GPACLEAR.bit.GPIO2 = 1;
    GpioDataRegs.GPACLEAR.bit.GPIO3 = 1;
    GpioDataRegs.GPACLEAR.bit.GPIO4 = 1;
    GpioDataRegs.GPACLEAR.bit.GPIO5 = 1;

    GpioCtrlRegs.GPAGMUX1.bit.GPIO2 = 0;
    GpioCtrlRegs.GPAGMUX1.bit.GPIO3 = 0;
    GpioCtrlRegs.GPAGMUX1.bit.GPIO4 = 0;
    GpioCtrlRegs.GPAGMUX1.bit.GPIO5 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO2 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO3 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO4 = 0;
    GpioCtrlRegs.GPAMUX1.bit.GPIO5 = 0;
    GpioCtrlRegs.GPADIR.bit.GPIO2 = 1;
    GpioCtrlRegs.GPADIR.bit.GPIO3 = 1;
    GpioCtrlRegs.GPADIR.bit.GPIO4 = 1;
    GpioCtrlRegs.GPADIR.bit.GPIO5 = 1;

    EDIS;
}

// Habilita (1) ou desabilita (0) o buffer de PWM da placa.
// O enable da 3PHGANINV e ATIVO EM NIVEL BAIXO.
void Gate_Enable(uint16_t liga){
#if EN_GATE_ATIVO_BAIXO
    if(liga) GpioDataRegs.GPDCLEAR.bit.GPIO124 = 1;   // 0 V -> habilita
    else     GpioDataRegs.GPDSET.bit.GPIO124 = 1;     // 3.3 V -> desabilita
#else
    if(liga) GpioDataRegs.GPDSET.bit.GPIO124 = 1;
    else     GpioDataRegs.GPDCLEAR.bit.GPIO124 = 1;
#endif
}

void Setup_ePWM(void){
    EALLOW;
    CpuSysRegs.PCLKCR2.bit.EPWM1 = 1;
    CpuSysRegs.PCLKCR0.bit.TBCLKSYNC = 0;

    // Frequencia de 20 kHz (up-down, EPWMCLK = 100 MHz): 2*TBPRD/100e6 = 50 us
    // Saida em nivel ALTO enquanto TBCTR < CMPA  ->  d = CMPA / TBPRD.
    // CMPA em sombra, carregado em TBCTR = 0: o duty escrito apos a amostra k
    // so atua no periodo k+1 e aparece em Vo a partir da amostra k+2 (nk = 2).
    EPwm1Regs.TBPRD = PWM_TBPRD;
    EPwm1Regs.CMPA.bit.CMPA = 0;            // inicia com duty 0 (partida suave no main)

    EPwm1Regs.TBPHS.bit.TBPHS = 0;
    EPwm1Regs.TBCTR = 0x0000;

    EPwm1Regs.TBCTL.bit.CTRMODE = TB_COUNT_UPDOWN;
    EPwm1Regs.TBCTL.bit.PHSEN = TB_DISABLE;
    EPwm1Regs.TBCTL.bit.HSPCLKDIV = TB_DIV1;
    EPwm1Regs.TBCTL.bit.CLKDIV = TB_DIV1;
    // Emulacao: FREE RUN. Se o CPU for pausado (Suspend/breakpoint) o PWM segue
    // chaveando com o ultimo CMPA. O padrao (0) congela a saida no estado atual:
    // se congelar em ALTO, a chave superior fica sempre fechada (Vo -> Vs na carga).
    EPwm1Regs.TBCTL.bit.FREE_SOFT = 3;

    EPwm1Regs.CMPCTL.bit.SHDWAMODE = CC_SHADOW;
    EPwm1Regs.CMPCTL.bit.LOADAMODE = CC_CTR_ZERO;

    EPwm1Regs.AQCTLA.bit.ZRO = AQ_SET;
    EPwm1Regs.AQCTLA.bit.CAU = AQ_CLEAR;
    EPwm1Regs.AQCTLA.bit.CAD = AQ_SET;
    EPwm1Regs.AQCTLA.bit.PRD = AQ_NO_ACTION;

    // Trigger para o ADC (SOCA) em TBCTR = 0
    EPwm1Regs.ETSEL.bit.SOCAEN = 1;
    EPwm1Regs.ETSEL.bit.SOCASEL = ET_CTR_ZERO;
    EPwm1Regs.ETPS.bit.SOCAPRD = ET_1ST;

    CpuSysRegs.PCLKCR0.bit.TBCLKSYNC = 1;
    EDIS;
}

void Setup_ADC(void){
    EALLOW;
    ADC_VO_REGS.ADCCTL2.bit.PRESCALE = 6;                 // ADCCLK = SYSCLK/4
    AdcSetMode(ADC_VO_MODULE, ADC_RESOLUTION_12BIT, ADC_SIGNALMODE_SINGLE);
    ADC_VO_REGS.ADCCTL1.bit.INTPULSEPOS = 1;              // flag no FIM da conversao
    ADC_VO_REGS.ADCCTL1.bit.ADCPWDNZ = 1;
    DELAY_US(1000);

    ADC_VO_REGS.ADCSOC0CTL.bit.CHSEL = ADC_VO_CANAL;
    ADC_VO_REGS.ADCSOC0CTL.bit.ACQPS = 99;                // 500 ns (fonte = R1||R2 = 2,7 kohm)
    ADC_VO_REGS.ADCSOC0CTL.bit.TRIGSEL = 5;               // ePWM1 SOCA

    ADC_VO_REGS.ADCINTSEL1N2.bit.INT1SEL = 0;             // EOC0
    ADC_VO_REGS.ADCINTSEL1N2.bit.INT1E = 1;
    ADC_VO_REGS.ADCINTFLGCLR.bit.ADCINT1 = 1;
    EDIS;
}
