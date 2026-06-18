# search_example.py
from db import SessionLocal
from sentence_transformers import SentenceTransformer
from sqlalchemy import text

EMBED_MODEL = "all-MiniLM-L6-v2"
K = 6

def embed_text(model, text_in):
    return model.encode([text_in], convert_to_numpy=True)[0].tolist()

def vector_to_pgvector_literal(vec):
    # Convert list[float] to PostgreSQL vector literal string like: [0.123, -0.234, ...]
    # Use repr to preserve numeric precision.
    clean = ",".join(repr(float(x)) for x in vec)
    return f"[{clean}]"

def search(q, k=K):
    model = SentenceTransformer(EMBED_MODEL)
    q_emb = embed_text(model, q)
    q_emb_literal = vector_to_pgvector_literal(q_emb)

    session = SessionLocal()
    try:
        # Interpolate the literal vector into the SQL string and cast to vector.
        # This avoids using a bound parameter with ::vector which causes driver/type issues.
        sql_text = (
            "SELECT id::text AS id, title, ingredients, source "
            f"FROM recipe ORDER BY embedding <-> '{q_emb_literal}'::vector LIMIT {int(k)}"
        )
        rows = session.execute(text(sql_text)).fetchall()
    finally:
        session.close()

    res = []
    for r in rows:
        res.append({"id": r.id, "title": r.title, "ingredients": r.ingredients, "source": r.source})
    return res

if __name__ == "_main_":
    q = "chicken curry"
    results = search(q)
    for i, r in enumerate(results):
        print(i+1, r["title"], "-", r["source"])