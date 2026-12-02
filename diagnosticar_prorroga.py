import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesar_pdfs as pp

def psql(sql): return pp.psql(sql)

print("--- hoy segun el servidor ---")
print(psql("select current_date"))
print("--- distribucion por prueba_inicio (sin pagar), 10-30 nov ---")
print(psql("""select prueba_inicio, count(*), count(*) filter (where pagado_hasta is null or pagado_hasta < current_date) as sin_pagar
              from accesos where prueba_inicio between '2026-11-10' and '2026-11-30' group by 1 order by 1"""))
print("--- origen: valores distintos en accesos ---")
print(psql("select coalesce(origen,'<null>'), count(*) from accesos group by 1 order by 2 desc"))
print("--- de los que tienen prueba_inicio 14,15,16,17 nov, su pagado_hasta ---")
print(psql("""select prueba_inicio, pagado_hasta, origen, count(*) from accesos
              where prueba_inicio in ('2026-11-14','2026-11-15','2026-11-16','2026-11-17') group by 1,2,3 order by 1"""))
