import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesar_pdfs as pp
def psql(sql): return pp.psql(sql)
print("--- cuentas pagadas hoy (pagado_hasta >= hoy), por origen ---")
print(psql("select coalesce(origen,'<null>'), count(*) from accesos where pagado_hasta >= current_date group by 1 order by 2 desc"))
print("--- de esas, cuantas ya tienen el bot de telegram vinculado (chat_id) ---")
print(psql("""select count(*) from accesos a where a.pagado_hasta >= current_date
              and exists (select 1 from telegram_vinculos t where t.user_id = a.user_id and t.chat_id is not null)"""))
print("--- de esas, cuantas NO tienen el bot vinculado todavia ---")
print(psql("""select count(*) from accesos a where a.pagado_hasta >= current_date
              and not exists (select 1 from telegram_vinculos t where t.user_id = a.user_id and t.chat_id is not null)"""))
