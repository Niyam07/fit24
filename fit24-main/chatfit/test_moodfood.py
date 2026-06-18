#!/usr/bin/env python3
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, MoodFood
from sentence_transformers import SentenceTransformer

load_dotenv()
engine = create_engine(os.getenv('DATABASE_URL'))
Session = sessionmaker(bind=engine)
session = Session()

# Initialize embedding model
model = SentenceTransformer('all-MiniLM-L6-v2')

# Test data
test_moodfood = MoodFood(
    title='Comfort Pizza',
    description='Warm cheese pizza perfect for feeling cozy',
    mood_tags=['happy', 'cozy', 'comfort'],
    tags=['italian', 'fast-food', 'comfort-food'],
    calories=250,
    macros={'protein': 12, 'carbs': 30, 'fat': 10},
    embedding=model.encode('Warm cheese pizza perfect for feeling cozy').tolist()
)

session.add(test_moodfood)
session.commit()
print(f'✓ Inserted MoodFood record with ID: {test_moodfood.id}')

# Test similarity search
query_embedding = model.encode('I want something warm and comforting').tolist()
results = session.query(MoodFood).order_by(
    MoodFood.embedding.cosine_distance(query_embedding)
).limit(1).all()

if results:
    for r in results:
        print(f'\n✓ Found matching food:')
        print(f'  Title: {r.title}')
        print(f'  Description: {r.description}')
        print(f'  Mood tags: {r.mood_tags}')
        print(f'  Calories: {r.calories}')
else:
    print('No results found')

session.close()
