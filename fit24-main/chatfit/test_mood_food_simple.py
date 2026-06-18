#!/usr/bin/env python3
"""
Simple test to verify mood food suggestions work by testing the retrieval logic directly
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_mood_food_retrieval():
    """Test that mood food retrieval works from FoodChoicesSurvey table"""

    print("Testing mood food retrieval from FoodChoicesSurvey table...")

    # Import required modules
    from db import SessionLocal
    from models import FoodChoicesSurvey
    from utils.sentiment_analyzer import SentimentAnalyzer
    from utils.groq_helper import GroqHelper
    from server import get_mood_food_scientific_justification, estimate_meal_calories

    # Test data
    test_cases = [
        {
            "message": "I'm feeling really stressed from work today",
            "expected_mood": "stressed",
            "remaining_cal": 400
        },
        {
            "message": "I'm so sad and down today",
            "expected_mood": "sad",
            "remaining_cal": 350
        },
        {
            "message": "I'm feeling bored and need something to cheer me up",
            "expected_mood": "bored",
            "remaining_cal": 300
        }
    ]

    sentiment = SentimentAnalyzer()
    groq = GroqHelper()

    for i, test_case in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test_case['message'][:50]}...")

        # Step 1: Detect mood
        mood_result = sentiment.detect_mood(test_case["message"])
        food_mood = mood_result.get('food_mood', 'neutral')
        print(f"  → Detected food mood: {food_mood}")

        # Step 2: Check if mood warrants suggestions
        negative_moods = ["sad", "stressed", "anxious", "bored"]
        should_suggest = food_mood in negative_moods and test_case["remaining_cal"] > 150
        print(f"  → Should suggest: {should_suggest} (remaining: {test_case['remaining_cal']} cal)")

        if should_suggest:
            # Step 3: Query FoodChoicesSurvey for mood-appropriate foods
            session = SessionLocal()
            try:
                comfort_foods = session.query(FoodChoicesSurvey).filter(
                    FoodChoicesSurvey.comfort_food_reasons.ilike(f'%{food_mood}%')
                ).limit(6).all()

                print(f"  → Found {len(comfort_foods)} comfort foods in database for '{food_mood}'")

                if comfort_foods:
                    mood_candidates = []
                    for food in comfort_foods:
                        if food.comfort_food and food.comfort_food.strip():
                                print(f"    Processing: {food.comfort_food}")
                                # Estimate calories
                                nutrition = estimate_meal_calories(food.comfort_food, groq)
                                print(f"      Estimated calories: {nutrition['calories']}, remaining: {test_case['remaining_cal']}")

                                # Check if it fits within remaining calories
                                if nutrition["calories"] <= test_case["remaining_cal"]:
                                    # Enhanced description with scientific justification
                                    scientific_justification = get_mood_food_scientific_justification(food_mood, food.comfort_food, nutrition)

                                    mood_candidates.append({
                                        "id": str(food.id),
                                        "title": food.comfort_food.strip(),
                                        "description": scientific_justification,
                                        "calories": nutrition["calories"],
                                        "macros": {
                                            "protein": nutrition["protein"],
                                            "carbs": nutrition["carbs"],
                                            "fats": nutrition["fats"]
                                        }
                                    })
                                else:
                                    print(f"      ❌ Exceeds calorie limit: {nutrition['calories']} > {test_case['remaining_cal']}")
                    for j, food in enumerate(viable_candidates[:2], 1):
                        title = food.get("title", "Unknown")
                        calories = food.get("calories", "?")
                        desc = food.get("description", "")[:100]
                        print(f"    {j}. {title} ({calories} cal) - {desc}...")

                else:
                    print("  ❌ No comfort foods found in database")

            except Exception as e:
                print(f"  ❌ Database error: {e}")
            finally:
                session.close()
        else:
            print("  → Skipping (mood doesn't warrant suggestions or insufficient calories)")

if __name__ == "__main__":
    test_mood_food_retrieval()