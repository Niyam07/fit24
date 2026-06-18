#!/usr/bin/env python3
"""
Test script for comfort food suggestions in goal_chat
"""

import requests
import json

# Test the goal_chat endpoint with recipe suggestion
def test_comfort_food_suggestions():
    print("Testing comfort food suggestions...")

    # First, create a test goal
    goal_data = {
        "user_id": "test_user_123",
        "goal_data": {
            "name": "Test Goal",
            "type": "weight_loss",
            "current_weight": 80,
            "target_weight": 75,
            "height": 170,
            "timeline_weeks": 12
        }
    }

    # Create goal
    response = requests.post("http://localhost:8000/goals/create", json=goal_data)
    if response.status_code != 200:
        print(f"Failed to create goal: {response.text}")
        return

    goal = response.json()["goal"]
    goal_id = goal["id"]
    print(f"Created goal: {goal_id}")

    # Test messages
    test_messages = [
        "I'm feeling stressed, suggest some recipes",
        "I'm sad today, what should I eat?",
        "I'm bored, give me some food ideas"
    ]

    for message in test_messages:
        print(f"\nTesting message: {message}")

        chat_data = {
            "user_id": "test_user_123",
            "goal_id": goal_id,
            "message": message,
            "conversation_data": {}
        }

        response = requests.post("http://localhost:8000/goal-chat", json=chat_data)
        if response.status_code == 200:
            data = response.json()
            recipe_suggestions = data.get("recipe_suggestions", [])
            print(f"  Found {len(recipe_suggestions)} recipe suggestions")
            for i, recipe in enumerate(recipe_suggestions[:2]):  # Show first 2
                print(f"    {i+1}. {recipe['title']} - {recipe['calories']} cal")
        else:
            print(f"  Error: {response.status_code} - {response.text}")

if __name__ == "__main__":
    test_comfort_food_suggestions()