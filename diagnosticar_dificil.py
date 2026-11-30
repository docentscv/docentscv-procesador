#!/usr/bin/env python3
import os, subprocess
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:800]); return None
    return r.stdout

print("--- accesos: total filas ---")
print(psql("select count(*) from accesos"))
print("--- accesos: pagado_el no nulo (han pagado alguna vez) ---")
print(psql("select count(*) from accesos where pagado_el is not null"))
print("--- accesos: pagado_hasta en el futuro (acceso activo ahora) ---")
print(psql("select count(*) from accesos where pagado_hasta >= current_date"))
print("--- accesos: origen (gratis_referidos vs normal) ---")
print(psql("select origen, count(*) from accesos group by 1 order by 2 desc"))
print("--- accesos: en plazo de prueba ahora mismo (<=15 dias desde prueba_inicio) ---")
print(psql("select count(*) from accesos where prueba_inicio is not null and current_date - prueba_inicio <= 15 and pagado_el is null"))
print("--- accesos: prueba terminada (>15 dias) sin pagar ---")
print(psql("select count(*) from accesos where prueba_inicio is not null and current_date - prueba_inicio > 15 and pagado_el is null and (pagado_hasta is null or pagado_hasta < current_date)"))
print("--- accesos: sin prueba_inicio (nunca empezaron prueba) ---")
print(psql("select count(*) from accesos where prueba_inicio is null"))
print("--- distribucion de dias desde prueba_inicio (para los que no han pagado) ---")
print(psql("select width_bucket(current_date - prueba_inicio, 0, 60, 12) as bucket, count(*) from accesos where prueba_inicio is not null and pagado_el is null group by 1 order by 1"))
print("--- compras: total y por prueba sí/no ---")
print(psql("select prueba, count(*) from compras group by 1"))
print("--- suscripciones: total pagos reales y suma importe ---")
print(psql("select count(*), coalesce(sum(importe_centimos),0) from suscripciones where pagado_en is not null"))
print("--- referidos: total usados ---")
print(psql("select count(*) from referidos"))
print("--- perfiles con nombre_pendiente true (no encontrados en listas) ---")
print(psql("select count(*) from perfiles where nombre_pendiente is true"))
print("--- telegram_vinculos: total vinculados ---")
print(psql("select count(*), count(*) filter (where chat_id is not null) from telegram_vinculos"))
print("--- config: claves relacionadas con funnel/visitas ---")
print(psql("select clave, left(valor,60) from config where clave ilike '%visita%' or clave ilike '%regist%' or clave ilike '%dias_prueba%'"))
