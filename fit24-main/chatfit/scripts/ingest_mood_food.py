#!/usr/bin/env python3
"""
Mood Food Seeding Pipeline

Reads mood_food_seed.csv and populates the MoodFood table in PostgreSQL.
Designed to be idempotent - updates existing records by title.

Usage:
    python scripts/ingest_mood_food.py
"""

import os
import json
import csv
import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

# Import the MoodFood model
sys.path.insert(0, str(Path(__file__).parent.parent))
from models import MoodFood

# Load environment variables
load_dotenv()

# Database setup
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/health_coach"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def parse_list_string(value):
    """
    Parse a list string like '[""happy"",""comfort""]' into a Python list.
    Handles JSON-formatted array strings.
    """
    if not value or value.strip() == "":
        return None
    try:
        # Replace escaped quotes with regular quotes and parse as JSON
        cleaned = value.replace('""', '"')
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        print(f"Warning: Could not parse list: {value}")
        return None


def parse_macros_string(value):
    """
    Parse macros JSON string like '{"protein":2,"carbs":18,"fat":8}' into a dict.
    """
    if not value or value.strip() == "":
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, ValueError):
        print(f"Warning: Could not parse macros: {value}")
        return None


def ingest_mood_food():
    """
    Read CSV and insert/update records into MoodFood table.
    """
    csv_path = Path(__file__).parent.parent / "data" / "mood_food_seed.csv"
    
    if not csv_path.exists():
        print(f"Error: CSV file not found at {csv_path}")
        return False
    
    db = SessionLocal()
    try:
        print(f"Reading CSV from: {csv_path}")
        
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        
        print(f"Found {len(rows)} rows to process")
        
        inserted = 0
        updated = 0
        
        for row in rows:
            title = row.get("title", "").strip()
            if not title:
                print("Skipping row with empty title")
                continue
            
            description = row.get("description", "").strip() or None
            mood_tags = parse_list_string(row.get("mood_tags", ""))
            tags = parse_list_string(row.get("tags", ""))
            calories = row.get("calories", "")
            calories = int(calories) if calories and calories.isdigit() else None
            macros = parse_macros_string(row.get("macros", ""))
            
            # Check if record exists by title
            existing = db.query(MoodFood).filter(MoodFood.title == title).first()
            
            if existing:
                # Update existing record
                existing.description = description
                existing.mood_tags = mood_tags
                existing.tags = tags
                existing.calories = calories
                existing.macros = macros
                db.add(existing)
                updated += 1
                print(f"✓ Updated: {title}")
            else:
                # Insert new record
                new_food = MoodFood(
                    title=title,
                    description=description,
                    mood_tags=mood_tags,
                    tags=tags,
                    calories=calories,
                    macros=macros,
                )
                db.add(new_food)
                inserted += 1
                print(f"✓ Inserted: {title}")
        
        db.commit()
        print(f"\n✅ Seeding complete!")
        print(f"   Inserted: {inserted} rows")
        print(f"   Updated:  {updated} rows")
        return True
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error during seeding: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = ingest_mood_food()
    exit(0 if success else 1)
