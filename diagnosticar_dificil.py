#!/usr/bin/env python3
import os, subprocess
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:800]); return None
    return r.stdout

for t in ['accesos','compras','referidos','ref_codigos','suscripciones']:
    print(f"--- columnas de {t} ---")
    print(psql(f"select column_name, data_type from information_schema.columns where table_name='{t}' order by ordinal_position"))

print("--- total usuarios (auth.users) ---")
print(psql("select count(*) from auth.users"))
print("--- total perfiles ---")
print(psql("select count(*) from perfiles"))
print("--- usuarios por semana de alta (auth.users) ---")
print(psql("select date_trunc('week', created_at)::date as semana, count(*) from auth.users group by 1 order by 1"))
