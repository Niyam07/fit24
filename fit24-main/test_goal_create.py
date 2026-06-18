#!/usr/bin/env python3
import requests
import json

# Test data
test_data = {
    "user_id": "test_user_123",
    "goal_data": {
        "name": "Test Weight Loss Goal",
        "type": "weight_loss",
        "current_weight": "70",
        "target_weight": "65",
        "height": "170",
        "age": "30",
        "activity_level": "moderate",
        "dietary_preferences": []
    }
}

try:
    response = requests.post(
        "http://localhost:8000/goals/create",
        json=test_data,
        headers={"Content-Type": "application/json"}
    )

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 500:
        print("❌ Got 500 error - investigating...")
    else:
        print("✅ Request successful")

except Exception as e:
    print(f"❌ Request failed: {e}")









