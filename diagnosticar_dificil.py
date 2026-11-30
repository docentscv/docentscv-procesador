#!/usr/bin/env python3
import os, subprocess
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:800]); return None
    return r.stdout
print("--- posiciones: filas totales y usuarios distintos con alguna posicion ---")
print(psql("select count(*), count(distinct persona_id) from posiciones"))
print("--- posiciones_especialidad: filas ---")
print(psql("select count(*) from posiciones_especialidad"))
print("--- personas: total filas (candidatos detectados en listas oficiales) ---")
print(psql("select count(*) from personas"))
print("--- cuantos perfiles tienen persona_id vinculada (buscando columna) ---")
print(psql("select column_name from information_schema.columns where table_name='perfiles'"))
