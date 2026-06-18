# scripts/insert_moodfood.py
import random
from db import SessionLocal
from models import MoodFood

def make_random_embedding(dim=384):
    return [random.uniform(-1.0, 1.0) for _ in range(dim)]

def main():
    s = SessionLocal()
    try:
        item = MoodFood(
            title="Chocolate Chip Cookie",
            description="Comforting cookie, small portion",
            mood_tags=["comfort", "happy"],
            tags=["dessert", "baked"],
            calories=200,
            macros={"protein": 3, "carbs": 28, "fats": 10},
            embedding=make_random_embedding(384),
        )
        s.add(item)
        s.commit()
        print("Inserted MoodFood id:", item.id)
    finally:
        s.close()

if __name__ == "__main__":
    main()