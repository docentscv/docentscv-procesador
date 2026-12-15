import os, psycopg2

def main():
    dsn = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("drop table if exists stripe_eventos")
    cur.execute("select to_regclass('public.stripe_eventos')")
    print("stripe_eventos ahora:", cur.fetchone())
    cur.close(); conn.close()

if __name__ == "__main__":
    main()
