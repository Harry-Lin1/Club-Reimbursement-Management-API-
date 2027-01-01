import psycopg

from app.config import DATABASE_URL

def get_connection():
	return psycopg.connect(DATABASE_URL)

def fetch_one(sql, params=None):
	with get_connection() as conn:
		with conn.cursor() as cur:
			cur.execute(sql, params)
			return cur.fetchone()

def fetch_all(sql, params=None):
	with get_connection() as conn:
		with conn.cursor() as cur:
			cur.execute(sql, params)
			return cur.fetchall()