#!/usr/bin/env python3
"""
Test script to verify mood food suggestions work in goal_chat endpoint
"""
import sys
import os
import json

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_mood_food_suggestions():
    """Test that mood food suggestions work by directly calling the endpoint logic"""

    print("Testing mood food suggestions in goal_chat endpoint...")

    # Import the server module to test directly
    try:
        import server
        print("✅ Server module imported successfully")
    except Exception as e:
        print(f"❌ Failed to import server: {e}")
        return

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

    for i, test_case in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test_case['message'][:50]}...")

        # Prepare request data
        request_data = {
            "message": test_case["message"],
            "goal_id": "test-goal-123",
            "remaining_calories": test_case["remaining_cal"],
            "user_id": "test-user-123"
        }

        try:
            # Call the goal_chat function directly
            # We need to mock the request object and other dependencies
            from unittest.mock import Mock
            from fastapi import Request

            # Create a mock request
            mock_request = Mock(spec=Request)
            mock_request.cookies = {}

            # Call the endpoint function
            result = await server.goal_chat(request_data)

            # Check if mood_food_suggestions are present
            mood_food_suggestions = result.get("mood_food_suggestions")

            if mood_food_suggestions:
                print(f"  ✅ Found {len(mood_food_suggestions)} mood food suggestions")
                for j, food in enumerate(mood_food_suggestions[:2], 1):
                    title = food.get("title", "Unknown")
                    calories = food.get("calories", "?")
                    desc = food.get("description", "")[:100]
                    print(f"    {j}. {title} ({calories} cal) - {desc}...")
            else:
                print("  ❌ No mood food suggestions found")

        except Exception as e:
            print(f"  ❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_mood_food_suggestions())