import os
import psycopg2

conn = psycopg2.connect(os.environ['DATABASE_URL'])
conn.autocommit = True
cur = conn.cursor()
cur.execute("select id, nombre_original, tipo, estado, mensaje from importaciones where nombre_original ilike '261203_lis_%'")
for r in cur.fetchall():
    print(r)
cur.execute("update importaciones set estado = 'pendiente', mensaje = null where nombre_original ilike '261203_lis_%' and estado = 'error' returning id, nombre_original")
print('Reseteadas a pendiente:', cur.fetchall())
cur.close()
conn.close()
