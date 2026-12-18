Arreglo minimo (no aplicado):
1) ballena_dorada.velas_yf (L294): si ticker termina en "=X" y tf=="1d", descargar "1h" (max 730 dias) y agregar
   con corte 22 UTC: h.index += 2h; resample("1D") O/H/L/C; quitar sabados. Arregla de una vez analista._diario,
   combo_estrella.diario (brujula), ballena_torneo._diario_yf (X1) y estudio_tabla.superior.
2) bot_pro._obtener_red (L532): si meta["tipo"]=="forex" y tf=="1d": remuestrear(obtener(nombre,"1h")) con el mismo
   corte 22 UTC. Arregla Tortugas USD/JPY (y salida canal).
3) Alternativa aun mas pequena: no hace falta pausar nada; X1 ya esta en silencio. Opcional flag FX_DIARIO_DE_1H=True.
