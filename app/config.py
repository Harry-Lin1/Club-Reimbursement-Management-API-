from dotenv import load_dotenv
import os 

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
JWT_SECRET = os.getenv("JWT_SECRET")

if DATABASE_URL is None:
	raise RuntimeError("DATABASE_URL is not set")

if JWT_SECRET is None:
	raise RuntimeError("JWT_SECRET is not set")

