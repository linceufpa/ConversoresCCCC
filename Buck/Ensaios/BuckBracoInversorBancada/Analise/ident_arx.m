%% Buck assincrono (braco A da BOOSTXL-3PHGANINV): modelo medio + ARX
% Entrada: razao ciclica d.  Saida: Vo medida (divisor 27k/3k + C1 100 nF).
% Le prbs_buck_d30.csv (t_s,duty,vo_V) se existir; senao usa o CSV simulado.
% Para outro arquivo:  arq = 'Testeident_limpo.csv'; run('ident_arx.m')
clearvars -except arq; clc; close all;
Fs = 20e3; Ts = 1/Fs; D0 = 0.30; Vs = 30; C = 41.666667e-6; L = 470e-6; R = 10;
R1 = 27e3; R2 = 3e3; C1 = 100e-9;
VF  = 2.5;                      % queda da conducao reversa do GaN [V] (estimada)
tau = (R1*R2/(R1+R2))*C1;       % polo do sensor (270 us)

%% Modelo medio (CCM) e modelo de pequenos sinais
Kdc = Vs + VF;  Vo0 = D0*Kdc - VF;  IL0 = Vo0/R;
w0 = 1/sqrt(L*C); zeta = 1/(2*R*C*w0);
Gvd = tf(Kdc*w0^2, [1 2*zeta*w0 w0^2]);     % planta
H   = tf(1, [tau 1]);                       % sensor
Gm  = Gvd*H;                                % o que o ADC enxerga
Gz  = c2d(Gm, Ts, 'zoh'); Gz.InputDelay = 1; % +1 amostra (CMPA em sombra)
fprintf('Vo0=%.2f V  IL0=%.3f A  f0=%.0f Hz  zeta=%.3f  f_sensor=%.0f Hz\n', ...
        Vo0, IL0, w0/2/pi, zeta, 1/(2*pi*tau));

%% Dados
if ~exist('arq', 'var'), arq = 'prbs_buck_d30.csv'; end
if ~isfile(arq), arq = 'dados_simulados_prbs_buck_d30.csv'; end
fprintf('Dados: %s\n', arq);
T = readtable(arq); u = T.duty; y = T.vo_V; N = numel(u);
Nid = round(2*N/3);
dado = iddata(y, u, Ts);  dado = detrend(dado);       % variaveis de desvio
did = dado(1:Nid); dval = dado(Nid+1:end);

%% ARX: compara ordens (na nb nk).  nk = 2: duty escrito apos a amostra k so
% aparece em y(k+2) (ADC no ZRO, CMPA em sombra carrega no ZRO seguinte).
ords = [2 2 2; 2 3 2; 3 3 1; 3 3 2; 3 4 2; 3 3 3];
for i = 1:size(ords,1)
    m = arx(did, ords(i,:));
    [~, fit] = compare(dval, m);
    fprintf('ARX [%d %d %d]  fit validacao = %.1f %%\n', ords(i,:), fit);
end
marx = arx(did, [3 3 2]);

%% OE: y = B/F u + e (ruido direto na saida). Mesmas ordens: [nb nf nk] = [3 3 2]
% O 'oe' parte de um chute (ARX/IV) e minimiza o erro de SIMULACAO (Gauss-Newton).
moe = oe(did, [3 3 2]);
[~, fit_oe] = compare(dval, moe);
fprintf('OE  [3 3 2]  fit validacao = %.1f %%   ganho DC = %.2f\n', fit_oe, dcgain(moe));
fprintf('ARX [3 3 2]  ganho DC = %.2f   (modelo medio: %.2f)\n', dcgain(marx), Kdc);
disp('polos OE (s):'); disp(log(pole(moe)).'/Ts)
disp(tf(marx, 'measured')); pole(marx)'
figure; compare(dval, marx, moe, Gz); grid on
figure; bode(Gvd, Gm, tf(marx.B, marx.A, Ts, 'Variable', 'z^-1'), tf(moe.B, moe.F, Ts, 'Variable', 'z^-1')); grid on
legend('G_{vd}', 'planta x sensor', 'ARX', 'OE');
