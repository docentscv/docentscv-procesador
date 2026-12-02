import os, psycopg2
con = psycopg2.connect(os.environ['DATABASE_URL']); con.autocommit = True; cur = con.cursor()

def q(sql, params=None):
    cur.execute(sql, params or ())
    cols = [d[0] for d in cur.description] if cur.description else []
    return cols, cur.fetchall()

print("--- definicion de admin_usuarios ---")
cols, rows = q("select pg_get_functiondef(oid) from pg_proc where proname = 'admin_usuarios'")
for r in rows: print(r[0])

print("--- columnas de telegram_vinculos ---")
cols, rows = q("select column_name, data_type from information_schema.columns where table_name='telegram_vinculos' order by ordinal_position")
for r in rows: print(r)
