import os
import psycopg2
from dotenv import load_dotenv
from passlib.hash import bcrypt

load_dotenv()

DEMO_PASSWORD = "demo1234"


def seed():
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("SELECT customer_unique_id FROM olist_customers LIMIT 5")
    ids = [r[0] for r in cur.fetchall()]

    password_hash = bcrypt.hash(DEMO_PASSWORD)
    for cid in ids:
        cur.execute(
            "INSERT INTO customer_creds (customer_unique_id, password_hash) VALUES (%s, %s) "
            "ON CONFLICT (customer_unique_id) DO NOTHING",
            (cid, password_hash),
        )
        print(cid, "-> password:", DEMO_PASSWORD)
    conn.commit()
    cur.close()
    conn.close()


if __name__ == "__main__":
    seed()