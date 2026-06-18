from sqlalchemy import create_engine
url = "postgresql://postgres:NewStrongPass123!@localhost:5432/health_coach_db"
engine = create_engine(url)
try:
    conn = engine.connect()
    print("? Connected to Postgres")
    conn.close()
except Exception as e:
    print("? Failed:", e)
