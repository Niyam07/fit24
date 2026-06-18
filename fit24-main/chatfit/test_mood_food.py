import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
engine = create_engine(os.getenv('DATABASE_URL'))

with engine.connect() as conn:
    result = conn.execute(text("SELECT COUNT(*) as count FROM mood_food"))
    count = result.fetchone()[0]
    print(f"✓ Total records in MoodFood: {count}")
    
    result = conn.execute(text("SELECT title, calories, mood_tags FROM mood_food ORDER BY title LIMIT 3"))
    print("\nFirst 3 records:")
    for row in result:
        print(f"  - {row[0]}: {row[1]} cal, moods: {row[2]}")
    
    # Check for mood coverage
    result = conn.execute(text("SELECT DISTINCT UNNEST(mood_tags) as mood FROM mood_food"))
    moods = sorted(set(row[0] for row in result))
    print(f"\nCovered moods: {', '.join(moods)}")
