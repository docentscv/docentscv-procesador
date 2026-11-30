import os, psycopg2
con = psycopg2.connect(os.environ['DATABASE_URL']); con.autocommit = True; cur = con.cursor()

def q(sql, params=None):
    cur.execute(sql, params or ())
    cols = [d[0] for d in cur.description] if cur.description else []
    return cols, cur.fetchall()

print("--- columnas de push_suscripciones ---")
cols, rows = q("select column_name, data_type from information_schema.columns where table_name='push_suscripciones' order by ordinal_position")
for r in rows: print(r)

print("--- total filas push_suscripciones ---")
cols, rows = q("select count(*) from push_suscripciones")
print(rows)

print("--- usuarios distintos con suscripcion push ---")
cols, rows = q("select count(distinct user_id) from push_suscripciones")
print(rows)

print("--- perfiles totales y con avisos email activado ---")
cols, rows = q("select count(*), count(*) filter (where avisos) from perfiles")
print(rows)

print("--- perfiles con avisos email activado pero SIN suscripcion push activa ---")
cols, rows = q("""
  select count(*) from perfiles p
  where p.avisos = true
  and not exists (select 1 from push_suscripciones ps where ps.user_id = p.id)
""")
print(rows)

print("--- de esos, cuantos tienen acceso activo (prueba o pagado) hoy ---")
cols, rows = q("""
  select count(*) from perfiles p
  join accesos a on a.user_id = p.id
  where p.avisos = true
  and not exists (select 1 from push_suscripciones ps where ps.user_id = p.id)
  and (a.pagado_hasta >= current_date or a.prueba_inicio >= current_date - 14)
""")
print(rows)

print("--- muestra de columnas de accesos (para el join de arriba) ---")
cols, rows = q("select column_name from information_schema.columns where table_name='accesos' order by ordinal_position")
print([r[0] for r in rows])
