import os, psycopg2

def main():
    dsn = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    cur = conn.cursor()
    with open("stripe_accesos.sql") as f:
        sql = f.read()
    cur.execute(sql)
    cur.execute("select to_regclass('public.stripe_eventos')")
    print("tabla creada:", cur.fetchone())
    cur.close(); conn.close()

if __name__ == "__main__":
    main()
