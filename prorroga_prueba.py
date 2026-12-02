#!/usr/bin/env python3
"""DocentsCV · Envío PUNTUAL (se lanza a mano una vez): a quien cumplió el día 15 de prueba el 30/11 o el
1/12/2026 y sigue sin pagar, avisa de una prórroga de 10 días y pide el motivo en 1 clic.
Por ahora, aunque se lance con SIMULAR=false, solo cuenta a cuántos afectaría: la actualización real de
`accesos` está pendiente de que Fede confirme un punto sobre el campo `origen` (ver avisos.py,
ACTUALIZAR_BD_CONFIRMADO, y avisos_prorroga.sql)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesar_pdfs as pp
import avisos

def main():
    psql, lit = pp.psql, pp.lit
    simular = os.environ.get('SIMULAR', 'true').strip().lower() == 'true'
    n = avisos.prorroga_prueba(psql, lit, simular=simular)
    if simular:
        print(f'\nSIMULACRO: afectaría a {n} persona(s). Para enviar de verdad, hace falta además poner '
              'ACTUALIZAR_BD_CONFIRMADO=True en avisos.py (pendiente de confirmar con Fede).')

if __name__ == '__main__': main()
