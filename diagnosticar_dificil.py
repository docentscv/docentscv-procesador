import os, psycopg2

def main():
    dsn = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    for fn in ["mi_acceso", "admin_dar_acceso", "mi_valor_prueba"]:
        cur.execute("select pg_get_functiondef(oid) from pg_proc where proname=%s", (fn,))
        rows = cur.fetchall()
        print(f"===== {fn} ({len(rows)} overloads) =====")
        for r in rows:
            print(r[0])
        print()
    cur.execute("""
        select column_name, data_type, is_nullable, column_default
        from information_schema.columns
        where table_name='accesos' order by ordinal_position
    """)
    print("===== accesos columns =====")
    for r in cur.fetchall():
        print(r)
    cur.execute("""
        select proname from pg_proc
        where proname ilike '%stripe%' or proname ilike '%pago%' or proname ilike '%compra%'
        order by 1
    """)
    print("===== functions matching stripe/pago/compra =====")
    for r in cur.fetchall():
        print(r[0])
    cur.close(); conn.close()

if __name__ == "__main__":
    main()
