#!/usr/bin/env python3
import os, subprocess, json
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:500])
        return None
    return r.stdout

print("=== admin_embudo(90) ===")
print(psql("select * from admin_embudo(90)"))
print("=== admin_plataformas(90) ===")
print(psql("select * from admin_plataformas(90)"))
print("=== admin_pruebas_caducadas ===")
print(psql("select * from admin_pruebas_caducadas()"))
print("=== admin_referidos ===")
print(psql("select * from admin_referidos()"))
print("=== conteo perfiles por estado (consulta directa) ===")
print(psql("select column_name from information_schema.columns where table_name='perfiles' order by ordinal_position"))
