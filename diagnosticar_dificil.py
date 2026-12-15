import os, psycopg2

def main():
    dsn = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    cur.execute("select pg_get_functiondef(oid) from pg_proc where proname='acceso_de'")
    print("===== acceso_de =====")
    for r in cur.fetchall():
        print(r[0])
    cur.execute("select clave, valor from config where clave in ('stripe_price_id','fin_curso') order by 1")
    print("===== config =====")
    for r in cur.fetchall():
        print(r)
    cur.execute("select column_name, data_type from information_schema.columns where table_name='compras' order by ordinal_position")
    print("===== compras columns =====")
    for r in cur.fetchall():
        print(r)
    cur.execute("select producto, count(*) from compras group by 1 order by 1")
    print("===== compras por producto =====")
    for r in cur.fetchall():
        print(r)
    cur.close(); conn.close()

if __name__ == "__main__":
    main()
