#!/usr/bin/env python3
"""DocentsCV · Envío PUNTUAL (se lanza a mano cuando quieras, no en cada pasada): presenta a quien tiene
la cuenta activa hoy (prueba o pagado) y email conocido los avisos PERSONALIZADOS a sus plazas y su
posición, tanto por Telegram como por email. No toca a nadie más."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesar_pdfs as pp
import avisos

def main():
    psql, lit = pp.psql, pp.lit
    simular = os.environ.get('SIMULAR', 'true').strip().lower() == 'true'
    n = avisos.recordar_canales(psql, lit, simular=simular)
    if simular:
        print(f'\nSIMULACRO: se enviarían {n} email(s). Para enviarlos de verdad, relanza este flujo con «simular» desmarcado.')

if __name__ == '__main__': main()
