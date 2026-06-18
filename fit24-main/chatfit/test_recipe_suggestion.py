#!/usr/bin/env python3
import requests
import json

# Test data for goal-chat with recipe suggestion
test_data = {
    "user_id": "test_user_123",
    "goal_id": "ced35b6c-7252-479b-ad47-b8163e37a864",
    "message": "suggest recipes for dinner",
    "conversation_data": {}
}

try:
    response = requests.post(
        "http://localhost:8000/goal-chat",
        json=test_data,
        headers={"Content-Type": "application/json"}
    )

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 200:
        data = response.json()
        print("✅ Recipe suggestion detection test successful")
        if data.get("recipe_suggestions_detected"):
            print(f"🍳 Detected recipe suggestions: {len(data['recipe_suggestions_detected'])} recipes")
        else:
            print("❌ No recipe suggestions detected")
    else:
        print("❌ Request failed")

except Exception as e:
    print(f"❌ Request failed: {e}")