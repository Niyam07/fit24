#!/usr/bin/env python3
"""
Test script for comfort food retrieval logic
"""
from db import SessionLocal
from models import FoodChoicesSurvey
from utils.sentiment_analyzer import SentimentAnalyzer
from utils.groq_helper import GroqHelper
from server import estimate_meal_calories

# Test the comfort food retrieval logic
sentiment = SentimentAnalyzer()
groq = GroqHelper()

message = 'I am feeling stressed'
mood_detection = sentiment.detect_mood(message)
food_mood = mood_detection.get('food_mood', 'neutral')
print(f'Detected food_mood: {food_mood}')

temp_session = SessionLocal()
comfort_foods = temp_session.query(FoodChoicesSurvey).filter(
    FoodChoicesSurvey.comfort_food_reasons.ilike(f'%{food_mood}%')
).limit(6).all()
print(f'Found {len(comfort_foods)} comfort foods for mood {food_mood}')

suggestions = []
for food in comfort_foods:
    if food.comfort_food and food.comfort_food.strip():
        nutrition = estimate_meal_calories(food.comfort_food, groq)
        print(f"  {food.comfort_food}: {nutrition['calories']} cal")
        if nutrition['calories'] <= 1200:  # Test with 1200 cal limit
            suggestions.append({
                'id': str(food.id),
                'title': food.comfort_food.strip(),
                'ingredients': food.comfort_food_reasons or 'Comfort food for emotional well-being',
                'calories': nutrition['calories'],
                'protein': nutrition['protein'],
                'carbs': nutrition['carbs'],
                'fats': nutrition['fats'],
                'confidence': nutrition.get('confidence', 'medium'),
                'source': 'comfort_food_survey'
            })

print(f'Generated {len(suggestions)} suggestions within calorie limit')
for s in suggestions[:2]:
    print(f'  - {s["title"]}: {s["calories"]} cal')

temp_session.close()