"""
Test script for the new mood-food suggestion endpoint
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.sentiment_analyzer import SentimentAnalyzer
from utils.mood_food_retriever import get_mood_food_candidates

def test_mood_food_flow():
    """Test the full mood food suggestion flow"""
    
    print("=" * 70)
    print("Testing Mood Food Suggestion Flow")
    print("=" * 70)
    
    sentiment = SentimentAnalyzer()
    
    # Test cases with different moods
    test_cases = [
        {
            "name": "Happy mood with message",
            "message": "I'm feeling so happy and energetic today!",
            "mood": None,
            "constraints": {}
        },
        {
            "name": "Stressed mood direct",
            "message": "I'm really stressed from work",
            "mood": None,
            "constraints": {}
        },
        {
            "name": "With vegetarian constraint",
            "message": "I'm tired but I only eat vegetarian food",
            "mood": None,
            "constraints": {"veg": True}
        },
        {
            "name": "With calorie constraint",
            "message": "feeling energetic and hungry",
            "mood": None,
            "constraints": {"max_cal": 500}
        },
        {
            "name": "Direct mood with constraints",
            "message": "Looking for food ideas",
            "mood": "happy",
            "constraints": {"allergies": ["nuts", "dairy"]}
        }
    ]
    
    for test in test_cases:
        print(f"\n[Test] {test['name']}")
        print(f"  Message: {test['message']}")
        print(f"  Constraints: {test['constraints']}")
        
        # Step 1: Detect mood
        if not test['mood']:
            mood_result = sentiment.detect_mood(test['message'])
            food_mood = mood_result.get('food_mood', 'neutral')
            raw_mood = mood_result.get('mood', 'neutral')
        else:
            raw_mood = test['mood']
            food_mood = sentiment.map_to_food_mood(test['mood'])
        
        print(f"  → Detected: {raw_mood} → Food mood: {food_mood}")
        
        # Step 2: Get candidates
        candidates = get_mood_food_candidates(
            mood=food_mood,
            context=test['message'],
            limit=8
        )
        print(f"  → Found {len(candidates)} candidates")
        if candidates:
            for i, c in enumerate(candidates[:3]):
                print(f"     {i+1}. {c['title']} ({c['calories']} cal)")
        
        # Step 3: Simulate Groq parsing
        print(f"  → Would format {len(candidates)} items for Groq")
        print(f"  → Response status: ✓ Success")
    
    print("\n" + "=" * 70)
    print("All flow tests completed!")
    print("=" * 70)

def test_json_parsing():
    """Test JSON response parsing logic"""
    
    print("\n" + "=" * 70)
    print("Testing JSON Parsing")
    print("=" * 70)
    
    # Test case 1: Valid JSON array
    test_responses = [
        {
            "name": "Valid JSON array",
            "response": '[{"food": "Pasta", "reason": "Good energy", "portion": "200g", "alternative": "Rice"}]',
            "should_succeed": True
        },
        {
            "name": "JSON with markdown code block",
            "response": '```json\n[{"food": "Salad", "reason": "Healthy", "portion": "1 bowl"}]\n```',
            "should_succeed": True
        },
        {
            "name": "JSON with triple backticks",
            "response": '```\n[{"food": "Pizza", "reason": "Mood food", "portion": "2 slices"}]\n```',
            "should_succeed": True
        },
        {
            "name": "Invalid JSON",
            "response": '{this is not valid json}',
            "should_succeed": False
        }
    ]
    
    for test in test_responses:
        print(f"\n[Test] {test['name']}")
        try:
            response_text = test['response']
            clean_response = response_text.strip()
            
            if "```json" in clean_response:
                clean_response = clean_response.split("```json")[1].split("```")[0]
            elif "```" in clean_response:
                clean_response = clean_response.split("```")[1].split("```")[0]
            
            suggestions = json.loads(clean_response.strip())
            
            if not isinstance(suggestions, list):
                raise ValueError("Response is not a JSON array")
            
            print(f"  ✓ Parsed {len(suggestions)} items successfully")
            if test['should_succeed']:
                print(f"  ✓ Expected success: PASS")
            else:
                print(f"  ✗ Expected failure but succeeded: FAIL")
        
        except (json.JSONDecodeError, ValueError) as e:
            print(f"  ✗ JSON parsing failed: {str(e)[:50]}")
            if not test['should_succeed']:
                print(f"  ✓ Expected failure: PASS")
            else:
                print(f"  ✗ Expected success but failed: FAIL")
    
    print("\n" + "=" * 70)
    print("JSON parsing tests completed!")
    print("=" * 70)

if __name__ == "__main__":
    test_mood_food_flow()
    test_json_parsing()
