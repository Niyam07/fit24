# models.py
"""
SQLAlchemy models for health coach application
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, Text, Float, TIMESTAMP, JSON, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, ARRAY
from sqlalchemy.orm import declarative_base
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector

Base = declarative_base()


def gen_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "app_user"
    id = Column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    email = Column(Text, unique=True, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class UserGoal(Base):
    __tablename__ = "user_goal"
    id = Column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    user_id = Column(PG_UUID(as_uuid=False), ForeignKey("app_user.id", ondelete="CASCADE"))
    height_cm = Column(Float)
    weight_kg = Column(Float)
    target_weight_kg = Column(Float)
    bmi = Column(Float)
    notes = Column(Text)  # Stores full goal context (JSON-like text)
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())


class MealLog(Base):
    __tablename__ = "meal_log"
    id = Column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    user_id = Column(PG_UUID(as_uuid=False), ForeignKey("app_user.id", ondelete="CASCADE"))
    meal_name = Column(Text, nullable=False)
    meal_type = Column(Text)  # breakfast/lunch/dinner/snacks
    calories = Column(Integer, nullable=False)
    macros = Column(JSON)  # {"protein": float, "carbs": float, "fat": float}
    source = Column(Text, nullable=False)  # "manual", "recipe", "ai_suggestion", "image", "text", "suggestion"
    mood = Column(Text)  # Optional mood when eating: "sad", "stressed", "happy", "bored", "anxious"
    eaten_at = Column(TIMESTAMP(timezone=True), server_default=func.now())  # When meal was consumed
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())  # When logged


class Recipe(Base):
    __tablename__ = "recipe"
    id = Column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    title = Column(Text)
    ingredients = Column(Text)
    instructions = Column(Text)
    source = Column(Text)
    embedding = Column(Vector(384))  # 384 for all-MiniLM-L6-v2


class MoodFood(Base):
    """Food items recommended for moods with vector embeddings for similarity search.

    Fields:
    - id: UUID primary key (stored as text UUID string for compatibility with existing models)
    - title: non-null text
    - description: optional text
    - mood_tags: array of text (e.g., ['happy','comfort'])
    - tags: array of text (e.g., cuisine, ingredients)
    - calories: integer (nullable)
    - macros: JSON object with macronutrients (nullable)
    - embedding: pgvector vector(384) for semantic search
    """

    __tablename__ = "mood_food"

    id = Column(PG_UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    title = Column(Text, nullable=False)
    description = Column(Text)
    mood_tags = Column(ARRAY(Text))
    tags = Column(ARRAY(Text))
    calories = Column(Integer, nullable=True)
    macros = Column(JSON)
    embedding = Column(Vector(384))


class FoodChoicesSurvey(Base):
    """Food Choices Survey data from Kaggle dataset.
    
    Stores survey responses about food preferences, eating habits, and demographics
    from college students. Used for analytics and RAG.
    
    Fields:
    - id: auto-increment integer primary key
    - All columns mapped from food_choices.csv with snake_case names
    - Text columns for preferences, reasons, and open-ended responses
    - Numeric columns for ratings, calorie estimates, and counts
    - Boolean-like columns for binary choices
    """
    
    __tablename__ = "food_choices_survey"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Demographics
    gender = Column(Integer)  # coded gender
    grade_level = Column(Integer)
    gpa = Column(Float)
    marital_status = Column(Float)
    
    # Education
    father_education = Column(Float)
    mother_education = Column(Float)
    
    # Profession/Employment
    father_profession = Column(Text)
    mother_profession = Column(Text)
    employment = Column(Float)
    
    # Location
    on_off_campus = Column(Float)
    
    # Diet current
    diet_current = Column(Text)
    diet_current_coded = Column(Integer)
    
    # Eating habits & behaviors
    breakfast = Column(Integer)
    coffee = Column(Integer)
    cook = Column(Float)
    eating_changes = Column(Text)
    eating_changes_coded = Column(Integer)
    eating_changes_coded1 = Column(Integer)
    eating_out = Column(Integer)
    exercise = Column(Float)
    
    # Comfort food
    comfort_food = Column(Text)
    comfort_food_reasons = Column(Text)
    comfort_food_reasons_coded = Column(Float)
    comfort_food_reasons_coded_1 = Column(Integer)
    
    # Food preferences
    cuisine = Column(Float)
    fav_cuisine = Column(Text)
    fav_cuisine_coded = Column(Integer)
    fav_food = Column(Float)
    food_childhood = Column(Text)
    healthy_meal = Column(Text)
    ideal_diet = Column(Text)
    ideal_diet_coded = Column(Integer)
    meals_dinner_friend = Column(Text)
    
    # Ethnic food preferences
    ethnic_food = Column(Integer)
    greek_food = Column(Integer)
    indian_food = Column(Integer)
    italian_food = Column(Integer)
    persian_food = Column(Float)
    thai_food = Column(Integer)
    
    # Calorie estimates
    calories_chicken = Column(Integer)
    calories_day = Column(Float)
    calories_scone = Column(Float)
    tortilla_calories = Column(Float)
    turkey_calories = Column(Integer)
    waffle_calories = Column(Integer)
    
    # Daily intake items
    drink = Column(Float)
    fries = Column(Integer)
    fruit_day = Column(Integer)
    soup = Column(Float)
    veggies_day = Column(Integer)
    
    # Health & lifestyle
    healthy_feeling = Column(Integer)
    income = Column(Float)
    life_rewarding = Column(Float)
    nutritional_check = Column(Integer)
    parents_cook = Column(Integer)
    pay_meal_out = Column(Integer)
    self_perception_weight = Column(Float)
    sports = Column(Float)
    type_sports = Column(Text)
    vitamins = Column(Integer)
    weight = Column(Text)