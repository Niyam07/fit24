# ingest_recipes.py
"""
Recipe ingestion script - loads recipes from CSV and creates embeddings
"""
import os
import pandas as pd
from sentence_transformers import SentenceTransformer
from db import SessionLocal, engine
from models import Base, Recipe
from sqlalchemy.exc import SQLAlchemyError

# Adjust these to where you put the recipe CSVs
FILES = [
    "./data/cuisiness.csv",
    "./data/sample_recipes.csv"
]

EMBED_MODEL = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")  # dim=384
BATCH_SIZE = int(os.getenv("INGEST_BATCH_SIZE", "128"))

def compute_embeddings(model, texts):
    return model.encode(texts, show_progress_bar=False, convert_to_numpy=True)

def normalize_row(r):
    title = str(r.get("name") or r.get("title") or r.get("recipe_name") or "").strip()
    ingredients = ""
    if "ingredients" in r:
        ingredients = r["ingredients"]
    elif "ingredients_list" in r:
        if isinstance(r["ingredients_list"], list):
            ingredients = ", ".join(r["ingredients_list"])
        else:
            ingredients = str(r["ingredients_list"])
    instructions = str(r.get("instructions") or r.get("steps") or "").strip()
    return title, ingredients.strip(), instructions

def main():
    os.makedirs("./data", exist_ok=True)
    model = SentenceTransformer(EMBED_MODEL)

    # Create tables if not exist
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()

    rows = []
    for file in FILES:
        if os.path.exists(file):
            try:
                df = pd.read_csv(file)
            except Exception as e:
                print(f"Failed to read {file}: {e}")
                continue
            for _, r in df.iterrows():
                title, ingredients, instructions = normalize_row(r)
                if not title and not ingredients:
                    continue
                rows.append({
                    "title": title,
                    "ingredients": ingredients,
                    "instructions": instructions,
                    "source": os.path.basename(file)
                })
        else:
            print(f"Warning: file not found: {file}")

    # Dedupe by title
    seen = set()
    to_insert = []
    for r in rows:
        key = (r["title"].lower() if r["title"] else "")[:250]
        if key and key in seen:
            continue
        seen.add(key)
        to_insert.append(r)

    print(f"Total recipes to process: {len(to_insert)}")

    # Batch-embed & insert
    for i in range(0, len(to_insert), BATCH_SIZE):
        batch = to_insert[i:i+BATCH_SIZE]
        texts = [(b["title"] + " . " + b["ingredients"])[:2000] for b in batch]
        embs = compute_embeddings(model, texts)  # numpy array (N, 384)
        for j, item in enumerate(batch):
            emb = embs[j].tolist()
            rec = Recipe(
                title=(item["title"] or "")[:1000],
                ingredients=(item["ingredients"] or "")[:2000],
                instructions=(item["instructions"] or "")[:5000],
                source=item.get("source"),
                embedding=emb
            )
            session.add(rec)
        try:
            session.commit()
            print(f"Inserted batch {i // BATCH_SIZE + 1} ({len(batch)} items)")
        except SQLAlchemyError as e:
            session.rollback()
            print(f"Commit failed: {e}")
    session.close()
    print("Done ingesting recipes.")

if __name__ == "__main__":
    main()