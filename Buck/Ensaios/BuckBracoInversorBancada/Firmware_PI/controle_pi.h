/*
 * controle_pi.h -- GERADO por Analise/projeto_controle.py (nao editar a mao)
 * PI discreto (forma incremental) projetado sobre o OE 3-3-2 do ensaio 2.
 *   u_k = u_(k-1) + PI_Q0 e_k + PI_Q1 e_(k-1) ,  e = vo_ref - vo   (u = razao ciclica)
 *   Kp = 0.006 ; Ki = 126.191 1/s (Ki*Ts = 0.00630957)
 * Margens no modelo: MF = 60.3 graus, MG = 10.9 dB,
 *   margem de modulo = 0.60, margem de atraso = 3.06 Ts
 */
#ifndef CONTROLE_PI_H_
#define CONTROLE_PI_H_
#define PI_KP   0.006f
#define PI_KI   126.191469f
#define PI_Q0   0.0123095734f
#define PI_Q1   -0.006f
#endif
