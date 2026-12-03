import os
import psycopg2

DATABASE_URL = os.environ['DATABASE_URL']

import descargar_conselleria as dc

n = dc.ahora_madrid()
tipos = dc.TIPOS_POR_DIA.get(n.weekday(), [])
print('Hoy toca:', tipos)

try:
    cands = dc.candidatos()
    print(f'candidatos() encontró {len(cands)} en la web ahora mismo:')
    for nom, u, tipo, cuerpo in cands:
        print(f'  - {nom} | tipo={tipo} | cuerpo={cuerpo} | {u}')
except Exception as e:
    print('ERROR en candidatos():', repr(e))

conn = psycopg2.connect(DATABASE_URL)
conn.autocommit = True
cur = conn.cursor()
cur.execute("select nombre_original, tipo, estado, creado from importaciones where creado::date = current_date order by creado desc")
rows = cur.fetchall()
print(f'\nEn la tabla importaciones de HOY hay {len(rows)} filas:')
for r in rows:
    print(' ', r)
cur.close()
conn.close()
