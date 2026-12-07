/*
 * Perifericos_setup.h
 * Buck + BOOSTXL-3PHGANINV + LAUNCHXL-F28379D (CPU1)
 */
#ifndef PERIFERICOS_SETUP_H_
#define PERIFERICOS_SETUP_H_

#include "F28x_Project.h"

// ---------------------------------------------------------------------------
// Divisor de tensao para medir Vo
// FATOR_DIVISOR calibrado na BOOSTXL com o multimetro na carga:
//   multimetro = 6.40 V | pino ADCINA3 = 1.29099 V (adc_raw = 1602)
//   fator = 6.40 / 1.29099 = 4.957
// R1 e R2 abaixo sao apenas informativos (nao entram na conta).
// ---------------------------------------------------------------------------
#define R1               27000.0f
#define R2               3300.0f
#define FATOR_DIVISOR    5.1285f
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
// Configuracao do experimento (ARX)
// ---------------------------------------------------------------------------
#define TAM_EXP          1500
#define TS_SEC           0.00005f       // Ts = 50 us (20 kHz)

// Prototipos
void Setup_GPIO(void);
void Setup_ePWM(void);
void Setup_ADC(void);
void Gate_Enable(uint16_t liga);

#endif /* PERIFERICOS_SETUP_H_ */
