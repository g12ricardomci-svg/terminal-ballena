# REGISTRO · indecisión → fuerza → continuidad (Aronson)

## 2026-12-19 05:37 UTC · Arranque
- Preregistro: investigacion/preregistro_indecision_fuerza.md, commit 6578861, sha256 6adbdfd01c6633d144eff7d5f2773ab7a19d24ebf7487c2235289341f19f78e6 (= el esperado 6adbdfd0…).
- Aprobación de la dueña: "Medir así" (definición tal cual).
- Datos: 26 npz verificados contra regimenes/trabajo/sha256_npz.txt: 26/26 OK. Zips Binance: zips ok=224 bad=0.
- Corte duro: nada >= 2023-01-01 cargado (base.cargar, assert en correr.py). EXAMEN sin tocar.

## sha256 del código (antes de mirar DECIDIR)
    636517f4860e2aafe50d1d34e5a3a75219589d9fb3c2f2df8a522ac4f1e58107  codigo/controles.py
    b061c781e1511163a0bcbc6cdd45b9ff4ea856f172c5fd0bea40f481ee85bcd0  codigo/correr.py
    ef53406aa3689b57bb8bbb6055293ffdbfe6317115772a84730d047cc7363622  codigo/indec.py
    3efa6930b60c3b05850a45b5d9ffcf6fb630ccfdcc3a94fe6c30346e3227085a  codigo/revision_visual.py
    12b6c65403d6f5b1684736fbcb8b763c20367bd3f36d54d70ac546ce122cad90  /home/user/terminal-ballena/investigacion/tres_regimenes/codigo/motor.py
    e3f0feb8452d7f9633e12600399721d8b7145256cc194f81b6fa1a171d3e7e6a  /home/user/terminal-ballena/investigacion/tres_regimenes/codigo/base.py

## 2026-12-19 05:40 UTC · v1: E0 y controles, luego ERROR DE CÓDIGO detectado en E2 (alerta de la gemela)
- v1 (sha256 indec.py ef53406a…): humo 20/20 tras corregir el COMPROBADOR a mano (no restaba las noches de 4H; el detector estaba bien),
  mirada al futuro 1000/1000, velas agregadas 800/800, revisión visual 10/10 dentro de la definición (2 "dudo" míos: I de 1-2 pips en 5m).
- E2 en DECIDIR v1: la gemela al azar dio bruta +0,096 R con |t| ≈ 27 en 5m R-1R/R-2R (y 2,3 en 15m R) → regla §7: CÓDIGO o DATOS.
- Diagnóstico (codigo/diag_gemela.py): cuando el SL queda dentro del spread al entrar (R ≤ spread + desliz; 22 % de 5m R, 3 % de 5m C),
  el motor (k = 0) sale AL NIVEL del SL, que está por encima del bid real: ganancia falsa. Gemela bruta en esos casos +0,23 a +0,52 R; fuera ≈ 0.
- Corrección v2 (19-dic): la entrada con el lado que dispara el SL ya en o más allá del SL cuenta como "entrada más allá del SL" (§4: se cuenta,
  no se opera; MT5 la rechaza por stops inválidos). En la gemela, si su SL ya está cruzado, sale al precio real con desliz doble (bruto 0).
  motor.py NO se toca. Se repite TODO desde DECIDIR (correr + controles). Suma 1 prueba: N = 41.
- Resultados v1 apartados en res/v1_con_error/ (no cuentan). Copia del código v1: trabajo/indec_v1_con_error.py.

## sha256 del código v2
    617b47258c9ee9c43f4ebe4b5ef35ce9cc8f46363c39e82534fd12d51b543b3d  codigo/analisis.py
    636517f4860e2aafe50d1d34e5a3a75219589d9fb3c2f2df8a522ac4f1e58107  codigo/controles.py
    b061c781e1511163a0bcbc6cdd45b9ff4ea856f172c5fd0bea40f481ee85bcd0  codigo/correr.py
    5338e39b92d5fa259f2a4643f487808637cb37af6e8eaa872d6da038eeca6a61  codigo/diag_gemela.py
    fbee8aae6c2ee6fc5b67fcd16226e35b94896c1d6baba9b93467a80e677243a9  codigo/indec.py
    3efa6930b60c3b05850a45b5d9ffcf6fb630ccfdcc3a94fe6c30346e3227085a  codigo/revision_visual.py

## 2026-12-19 05:51 UTC · v2: controles repetidos y DECIDIR
- Humo 20/20 (12 señales + 8 llenados de limitada, 3+2 por tf), mirada al futuro 1000/1000, velas agregadas 800/800 (res/controles.md).
- Revisión visual (res/revision_visual.md) hecha por Aronson, NO por la dueña: 10/10 I+F cumplen y parecen indecisión+fuerza
  (2 "dudo": I de 1-2 pips en 5m de madrugada); 5/5 control correctos (2 son casi-I que fallan una mecha por 1 punto).
- Base = azar: diferencia azar − base (mismos estratos) 0,0000 / −0,0001 / −0,0002 / +0,0004 ATR (< 0,005) → código OK.
- E1: 16/16 pasan (≥ 1.837 ops, 26 mercados). E2: 0/16. Ninguna relajación procede (nadie muere en E1 por falta de operaciones).
- Alerta residual de la gemela en 5m (|t| 3,3 C; 7,5 R) diagnosticada (codigo/diag_gemela2.py): en R la gemela entra a la apertura
  del minuto de llenado y "sabe" que en ese minuto el precio fue contra la señal (gemela en contra +0,31 R, a favor −0,27 R);
  en C −0,007 R por barreras asimétricas (SL cerca/TP lejos con R ≈ spread) en un mercado que revierte. No afecta a las operaciones
  de la regla; NO se corrige (no cambia nada: 5m tiene bruta ≤ 0 y neta −0,40 a −0,57 R). Se anota como diagnóstico CÓDIGO/DATOS.
- Supervivientes de E2 para E3: NINGUNO. E3/E4 formales no se corren. EXAMEN NO se abre (queda intacto).

## Congelado antes de abrir VALIDAR (P1 en VALIDAR y P2 en sombra)
- preregistro sha256 6adbdfd01c6633d144eff7d5f2773ab7a19d24ebf7487c2235289341f19f78e6
    617b47258c9ee9c43f4ebe4b5ef35ce9cc8f46363c39e82534fd12d51b543b3d  codigo/analisis.py
    636517f4860e2aafe50d1d34e5a3a75219589d9fb3c2f2df8a522ac4f1e58107  codigo/controles.py
    b061c781e1511163a0bcbc6cdd45b9ff4ea856f172c5fd0bea40f481ee85bcd0  codigo/correr.py
    5338e39b92d5fa259f2a4643f487808637cb37af6e8eaa872d6da038eeca6a61  codigo/diag_gemela.py
    bbd9fc98d24940fa32eebc2461d18a9159246e64ad9adf6029c5a2fd7019d407  codigo/diag_gemela2.py
    fbee8aae6c2ee6fc5b67fcd16226e35b94896c1d6baba9b93467a80e677243a9  codigo/indec.py
    3efa6930b60c3b05850a45b5d9ffcf6fb630ccfdcc3a94fe6c30346e3227085a  codigo/revision_visual.py
- Lista de supervivientes: [] (vacía).

## 2026-12-19 05:52 UTC · VALIDAR (P1 formal; P2 solo en sombra) y cierre
- P1: ninguna de las 8 pruebas pasa (ΔA p = 0,03/0,16/0,62/0,90 en DECIDIR; 0,25/0,32/0,73/0,61 en VALIDAR; ΔB negativo en todas).
- P2: 0/16 pasan E2. E3, E4, E5 = 0. EXAMEN NO ABIERTO (intacto). Relajaciones RL1/RL2: no proceden (nadie murió en E1). N = 41 (40 + 1 por el error de código v1).
- Hoja: res/hoja_recuento.md. Tablas: res/base_DECIDIR_P1.csv, res/base_VALIDAR_P1.csv, res/base_DECIDIR_P2.csv, res/base_VALIDAR_P2.csv (sombra).
- Disco: trabajo/ ≈ 1,5 GB (pickles por mercado).
