#!/usr/bin/env python3
import os, subprocess
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:800]); return None
    return r.stdout

print("--- hoy segun el servidor ---")
print(psql("select current_date"))
print("--- dias exactos desde prueba_inicio, sin pagar, agrupado ---")
print(psql("select (current_date - prueba_inicio) as dias, count(*) from accesos where prueba_inicio is not null and pagado_el is null group by 1 order by 1"))
print("--- origen = '' : min y max prueba_inicio ---")
print(psql("select min(prueba_inicio), max(prueba_inicio), count(*) from accesos where coalesce(origen,'')=''"))
print("--- los 2 de stripe: detalle ---")
print(psql("select user_id, prueba_inicio, pagado_hasta, pagado_el, actualizado from accesos where origen='stripe'"))
print("--- compras: detalle (producto, token, creado) ---")
print(psql("select producto, prueba, creado from compras order by creado"))
print("--- cuantos perfiles tienen posicion_bolsa o lista_codigo rellenos (=usaron Mi apartado de verdad) ---")
print(psql("select count(*) filter (where lista_codigo is not null), count(*) filter (where posicion_bolsa is not null), count(*) from perfiles"))
print("--- actividad reciente: avisos_fecha / push_fecha no nulos en ultimos 7 y 14 dias ---")
print(psql("select count(*) filter (where avisos_fecha >= now() - interval '7 days'), count(*) filter (where avisos_fecha >= now() - interval '14 days'), count(*) filter (where push_fecha >= now() - interval '7 days') from perfiles"))
