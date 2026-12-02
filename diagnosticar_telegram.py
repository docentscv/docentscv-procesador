import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesar_pdfs as pp

def psql(sql): return pp.psql(sql)

print("--- columnas de telegram_vinculos ---")
print(psql("select column_name, data_type from information_schema.columns where table_name='telegram_vinculos' order by ordinal_position"))
print("--- total vinculos y activos (no parados) ---")
print(psql("select count(*) as total, count(*) filter (where chat_id is not null) as con_chat from telegram_vinculos"))
print("--- muestra de 5 filas ---")
print(psql("select * from telegram_vinculos limit 5"))
print("--- total perfiles ---")
print(psql("select count(*) from perfiles"))
print("--- cuentas con acceso activo hoy (prueba o pagado) ---")
print(psql("select count(*) from accesos where pagado_hasta >= current_date or prueba_inicio >= current_date - 14"))
