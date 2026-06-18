#!/usr/bin/env python3
"""
Food Choices Survey Ingestion Script

Reads the Kaggle Food Choices dataset from data/food_choices.csv and populates
the FoodChoicesSurvey table in PostgreSQL. Designed to be idempotent - truncates
and reloads the entire table on each run.

Usage:
    python scripts/ingest_food_choices.py

Environment:
    - Uses DATABASE_URL from .env (defaults to localhost:5433 docker postgres)
    - Pandas and SQLAlchemy required
"""

import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Import the FoodChoicesSurvey model
sys.path.insert(0, str(Path(__file__).parent.parent))
from models import FoodChoicesSurvey

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Database setup
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5433/health_coach"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def map_csv_to_model(df):
    """
    Map DataFrame columns to FoodChoicesSurvey model fields.
    
    Handles:
    - CSV column name to snake_case model field mapping
    - Type conversion (NaN to None, numeric parsing)
    - Special handling for duplicate column names (e.g., comfort_food_reasons_coded.1)
    """
    
    # Column mapping: CSV column -> model field
    # Note: CSV has duplicate 'comfort_food_reasons_coded' so pandas adds '.1'
    column_mapping = {
        'GPA': 'gpa',
        'Gender': 'gender',
        'breakfast': 'breakfast',
        'calories_chicken': 'calories_chicken',
        'calories_day': 'calories_day',
        'calories_scone': 'calories_scone',
        'coffee': 'coffee',
        'comfort_food': 'comfort_food',
        'comfort_food_reasons': 'comfort_food_reasons',
        'comfort_food_reasons_coded': 'comfort_food_reasons_coded',
        'cook': 'cook',
        'comfort_food_reasons_coded.1': 'comfort_food_reasons_coded_1',
        'cuisine': 'cuisine',
        'diet_current': 'diet_current',
        'diet_current_coded': 'diet_current_coded',
        'drink': 'drink',
        'eating_changes': 'eating_changes',
        'eating_changes_coded': 'eating_changes_coded',
        'eating_changes_coded1': 'eating_changes_coded1',
        'eating_out': 'eating_out',
        'employment': 'employment',
        'ethnic_food': 'ethnic_food',
        'exercise': 'exercise',
        'father_education': 'father_education',
        'father_profession': 'father_profession',
        'fav_cuisine': 'fav_cuisine',
        'fav_cuisine_coded': 'fav_cuisine_coded',
        'fav_food': 'fav_food',
        'food_childhood': 'food_childhood',
        'fries': 'fries',
        'fruit_day': 'fruit_day',
        'grade_level': 'grade_level',
        'greek_food': 'greek_food',
        'healthy_feeling': 'healthy_feeling',
        'healthy_meal': 'healthy_meal',
        'ideal_diet': 'ideal_diet',
        'ideal_diet_coded': 'ideal_diet_coded',
        'income': 'income',
        'indian_food': 'indian_food',
        'italian_food': 'italian_food',
        'life_rewarding': 'life_rewarding',
        'marital_status': 'marital_status',
        'meals_dinner_friend': 'meals_dinner_friend',
        'mother_education': 'mother_education',
        'mother_profession': 'mother_profession',
        'nutritional_check': 'nutritional_check',
        'on_off_campus': 'on_off_campus',
        'parents_cook': 'parents_cook',
        'pay_meal_out': 'pay_meal_out',
        'persian_food': 'persian_food',
        'self_perception_weight': 'self_perception_weight',
        'soup': 'soup',
        'sports': 'sports',
        'thai_food': 'thai_food',
        'tortilla_calories': 'tortilla_calories',
        'turkey_calories': 'turkey_calories',
        'type_sports': 'type_sports',
        'veggies_day': 'veggies_day',
        'vitamins': 'vitamins',
        'waffle_calories': 'waffle_calories',
        'weight': 'weight',
    }
    
    # Rename columns to model fields
    df_mapped = df.rename(columns=column_mapping)
    
    # Select only mapped columns and keep them in order
    mapped_cols = [col for col in column_mapping.values() if col in df_mapped.columns]
    df_clean = df_mapped[mapped_cols].copy()
    
    # Replace NaN with None for proper NULL handling
    df_clean = df_clean.where(pd.notna(df_clean), None)
    
    # Explicit type conversions to match model
    # GPA should be float
    if 'gpa' in df_clean.columns:
        df_clean['gpa'] = pd.to_numeric(df_clean['gpa'], errors='coerce')
    
    return df_clean


def ingest_food_choices():
    """
    Read food_choices.csv and load into FoodChoicesSurvey table.
    
    Truncates the table first for idempotency, then bulk-inserts all rows.
    """
    csv_path = Path(__file__).parent.parent / "data" / "food_choices.csv"
    
    if not csv_path.exists():
        logger.error(f"CSV file not found at {csv_path}")
        return False
    
    db = SessionLocal()
    try:
        logger.info(f"Reading CSV from: {csv_path}")
        
        # Read CSV
        df = pd.read_csv(csv_path)
        logger.info(f"Loaded {len(df)} rows, {len(df.columns)} columns from CSV")
        logger.info(f"CSV columns: {df.columns.tolist()}")
        
        # Map columns to model fields
        df_clean = map_csv_to_model(df)
        logger.info(f"Mapped to {len(df_clean.columns)} model fields")
        logger.info(f"Mapped columns: {df_clean.columns.tolist()}")
        
        # Show dtypes
        logger.info("DataFrame dtypes:")
        for col, dtype in df_clean.dtypes.items():
            logger.info(f"  {col}: {dtype}")
        
        # Truncate existing table (idempotency)
        logger.info("Truncating food_choices_survey table...")
        db.execute(text("TRUNCATE TABLE food_choices_survey RESTART IDENTITY CASCADE;"))
        db.commit()
        logger.info("Table truncated")
        
        # Bulk insert using pandas to_sql in smaller batches
        logger.info(f"Inserting {len(df_clean)} rows into food_choices_survey...")
        # Pandas to_sql is slow with large result sets, split into chunks of 10
        chunk_size = 10
        for i in range(0, len(df_clean), chunk_size):
            chunk = df_clean.iloc[i:i+chunk_size]
            try:
                chunk.to_sql(
                    'food_choices_survey',
                    con=engine,
                    if_exists='append',
                    index=False,
                    method='multi'
                )
                if (i + chunk_size) % 50 == 0 or (i + chunk_size) >= len(df_clean):
                    logger.info(f"  Inserted {min(i + chunk_size, len(df_clean))}/{len(df_clean)} rows")
            except Exception as e:
                logger.error(f"❌ Error inserting rows {i}-{i+chunk_size}: {type(e).__name__}: {e}")
                raise
        
        db.commit()
        
        logger.info(f"✅ Successfully ingested {len(df_clean)} rows")
        logger.info(f"   Columns mapped: {len(df_clean.columns)}")
        
        # Verify row count
        count_result = db.execute(text("SELECT COUNT(*) FROM food_choices_survey;"))
        count = count_result.scalar()
        logger.info(f"   Verification: {count} rows now in database")
        
        return True
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Error during ingestion: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("Food Choices Survey Ingestion")
    logger.info("=" * 60)
    logger.info(f"Database: {DATABASE_URL}")
    
    success = ingest_food_choices()
    
    if success:
        logger.info("=" * 60)
        logger.info("✅ Ingestion complete!")
        logger.info("=" * 60)
        exit(0)
    else:
        logger.error("=" * 60)
        logger.error("❌ Ingestion failed!")
        logger.error("=" * 60)
        exit(1)
