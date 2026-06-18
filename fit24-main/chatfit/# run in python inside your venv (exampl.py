# run in python inside your venv (example)
from db import SessionLocal
from sqlalchemy import text

q_emb = [0.0] * 384  # replace with your query embedding (list of 384 floats)
q_literal = "[" + ",".join(map(str, q_emb)) + "]"
sql = text(f"""
    SELECT id::text, title, (embedding <-> '{q_literal}'::vector) AS distance
    FROM mood_food
    ORDER BY embedding <-> '{q_literal}'::vector
    LIMIT 5
""")
s = SessionLocal()
rows = s.execute(sql).fetchall()
for r in rows:
    print(r)
s.close()