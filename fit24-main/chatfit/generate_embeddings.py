import os
from sentence_transformers import SentenceTransformer
from db import SessionLocal
from models import Recipe

def main():
    try:
        embedder = SentenceTransformer("all-MiniLM-L6-v2")
        print("✅ Embedder initialized successfully.")
    except Exception as e:
        print(f"❌ Failed to initialize embedder: {e}")
        return

    session = SessionLocal()
    try:
        recipes = session.query(Recipe).filter(Recipe.embedding.is_(None)).all()
        total_recipes = len(recipes)
        print(f"Found {total_recipes} recipes without embeddings.")

        count = 0
        for recipe in recipes:
            search_text = f"{recipe.title} {recipe.ingredients[:500]}"
            embedding = embedder.encode([search_text])[0].tolist()
            recipe.embedding = embedding
            session.commit()  # Commit each update
            count += 1
            if count % 10 == 0 or count == total_recipes:
                print(f"Generated embeddings for {count} recipes")

        print(f"✅ Generated embeddings for {count} recipes total")

    except Exception as e:
        print(f"❌ Database operation failed: {e}")
        session.rollback()
    finally:
        session.close()

if __name__ == "__main__":
    main()