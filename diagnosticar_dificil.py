#!/usr/bin/env python3
import os, subprocess
def psql(sql):
    r = subprocess.run(['psql', os.environ['DATABASE_URL'], '-v', 'ON_ERROR_STOP=1', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print('ERROR:', r.stderr.strip()[:800]); return None
    return r.stdout

print("=== tablas ===")
print(psql("select table_name from information_schema.tables where table_schema='public' order by 1"))
