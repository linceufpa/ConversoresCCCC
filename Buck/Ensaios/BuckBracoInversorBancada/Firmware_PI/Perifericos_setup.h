/*
 * Perifericos_setup.h
 * Buck ASSINCRONO no braco A da BOOSTXL-3PHGANINV + LAUNCHXL-F28379D (CPU1)
 *   - chave superior (EPWM1A / GPIO0) chaveando
 *   - chave inferior (GPIO1) mantida em nivel BAIXO (OFF): a corrente de roda
 *     livre passa pela conducao reversa do GaN (queda ~2-3 V)
 * Parametros do ensaio: Vs = 30 V, L = 470 uH, C = 41,67 uF, R = 10 ohm,
 * Fs = 20 kHz, d0 = 0,30.
 */
#ifndef PERIFERICOS_SETUP_H_
#define PERIFERICOS_SETUP_H_

#include "F28x_Project.h"

// ---------------------------------------------------------------------------
// Divisor de tensao para medir Vo (ADCINA3) com filtro RC no pino
//   R1 = 27 kohm (serie), R2 = 3 kohm (para o terra), C1 = 100 nF (em R2)
//   Vpino = Vo * R2/(R1+R2) = Vo/10   (Vo = 7,25 V -> 0,725 V no pino)
//   Polo do sensor: 1/(2*pi*(R1||R2)*C1) = 1/(2*pi*2,7k*100n) ~ 589 Hz
//   (ABAIXO da ressonancia LC de ~1,14 kHz: entra no modelo identificado!)
// FATOR_DIVISOR nominal = (R1+R2)/R2 = 10 (so referencia: NAO confere).
//
// CALIBRACAO MEDIDA (multimetro no capacitor x pino_media, Vs = 30 V, 25/11/2026):
//   d = 0,20 -> Vo = 3,50 V , pino = 0,72 V
//   d = 0,25 -> Vo = 4,88 V , pino = 0,94 V
//   d = 0,30 -> Vo = 6,30 V , pino = 1,15 V
//   Reta:  Vo = 6,510 * Vpino - 1,204   (erro <= 0,035 V)
// A razao Vo/Vpino NAO e constante (4,9 a 5,5): ha offset, por isso a
// calibracao e afim (ganho + offset) e nao um fator unico. O caminho real ate
// o ADCINA3 difere do divisor 27k/3k descrito acima: conferir na placa.
// Valida medida entre 3,5 e 6,3 V; fora disso e extrapolacao.
// ---------------------------------------------------------------------------
#define R1               27000.0f
#define R2               3000.0f
#define C1_FILTRO        100.0e-9f
#define FATOR_DIVISOR    ((R1 + R2) / R2)
#define CAL_GANHO        6.510f         // Vo = CAL_GANHO * Vpino + CAL_OFFSET
#define CAL_OFFSET       (-1.204f)      // [V]
#define VREF_ADC         3.3f
#define MAX_ADC_VAL      4095.0f

// ---------------------------------------------------------------------------
// Canal do ADC usado para Vo
// NAO USE o ADCINA0 (J3-30): na BOOSTXL-3PHGANINV esse pino recebe a
// referencia VREF 3.3 V da placa (o ADC le 4095 sempre).
// ---------------------------------------------------------------------------
#define ADC_VO_REGS      AdcaRegs
#define ADC_VO_RESULT    AdcaResultRegs
#define ADC_VO_MODULE    ADC_ADCA
#define ADC_VO_CANAL     3

// ---------------------------------------------------------------------------
// Enable do buffer de PWM da 3PHGANINV (BoosterPack pino 13)
// ATIVO EM NIVEL BAIXO. LaunchPad F28379D, site 1 (J1-J4): GPIO124
// ---------------------------------------------------------------------------
#define EN_GATE_ATIVO_BAIXO  1

// ---------------------------------------------------------------------------
// LED de falha (GPIO34). Os LEDs da LaunchPad F28379D costumam acender com
// nivel BAIXO: 1 = ativo em nivel baixo. CONFIRME no esquematico e ajuste.
// ---------------------------------------------------------------------------
#define LED_FALHA_ATIVO_BAIXO  1

// ---------------------------------------------------------------------------
// PWM: 20 kHz, contador up-down, EPWMCLK = 100 MHz
//   periodo = 2*TBPRD/100e6 = 50 us ; razao ciclica d = CMPA / TBPRD
// ---------------------------------------------------------------------------
#define PWM_TBPRD        2500
#define TS_SEC           0.00005f       // Ts = 50 us (20 kHz)

// ---------------------------------------------------------------------------
// Configuracao do experimento (ARX)
// ---------------------------------------------------------------------------
#define TAM_EXP          1500           // amostras gravadas (75 ms)

// Prototipos
void Setup_GPIO(void);
void Setup_ePWM(void);
void Setup_ADC(void);
void Gate_Enable(uint16_t liga);

#endif /* PERIFERICOS_SETUP_H_ */
