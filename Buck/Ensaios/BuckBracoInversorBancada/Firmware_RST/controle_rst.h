/*
 * controle_rst.h -- GERADO por Analise/projeto_controle.py (nao editar a mao)
 * RST por alocacao de polos (Landau) sobre o OE 3-3-2 do ensaio 2.
 *   S(q^-1) u = T r - R(q^-1) y ;  S = (1-q^-1) S' (integrador), R = (1+q^-1) R'
 *   P = polo duplo em 700 Hz (zeta = 1) x polos da planta x auxiliares em 0,4 ; T = R(1)
 * Margens no modelo: MF = 54.0 graus, MG = 8.5 dB,
 *   margem de modulo = 0.59, margem de atraso = 3.09 Ts
 * Lei com anti-windup:  u_k = ( T r_k - sum R_i y_(k-i) - sum_(i>=1) S_i u_sat(k-i) ) / S_0
 */
#ifndef CONTROLE_RST_H_
#define CONTROLE_RST_H_
#define RST_NR  4
#define RST_NS  5
#define RST_T   0.000283269676f
static const float RST_R[RST_NR + 1] = { 0.00841412707f, -0.0112778379f, -0.00413727594f, 0.0114194727f, -0.00413521629f };
static const float RST_S[RST_NS + 1] = { 1.0f, -2.80517995f, 2.89022078f, -1.49560369f, 0.567860904f, -0.157298044f };
#endif
