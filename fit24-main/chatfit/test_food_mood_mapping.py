"""
Test script for SentimentAnalyzer food mood mapping
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.sentiment_analyzer import SentimentAnalyzer

def test_food_mood_mapping():
    """Test the map_to_food_mood method and detect_mood integration"""
    
    analyzer = SentimentAnalyzer()
    
    print("=" * 70)
    print("Testing SentimentAnalyzer Food Mood Mapping")
    print("=" * 70)
    
    # Test 1: Direct mapping tests
    print("\n[Test 1] Direct mood mapping:")
    test_cases = [
        ('happy', 'happy'),
        ('energetic', 'happy'),
        ('excited', 'happy'),
        ('tired', 'bored'),
        ('exhausted', 'bored'),
        ('stressed', 'stressed'),
        ('anxious', 'anxious'),
        ('nervous', 'anxious'),
        ('sad', 'sad'),
        ('down', 'sad'),
        ('angry', 'angry'),
        ('frustrated', 'angry'),
        ('calm', 'neutral'),
        ('relaxed', 'neutral'),
        ('neutral', 'neutral'),
        ('unknown_mood', 'neutral'),  # Should default
    ]
    
    for mood, expected in test_cases:
        result = analyzer.map_to_food_mood(mood)
        status = "✓" if result == expected else "✗"
        print(f"  {status} {mood:15} -> {result:10} (expected: {expected})")
    
    # Test 2: detect_mood returns food_mood
    print("\n[Test 2] detect_mood includes food_mood field:")
    test_messages = [
        ("I'm feeling happy!", 'happy'),
        ("I'm so tired", 'bored'),
        ("I'm really stressed", 'stressed'),
        ("feeling calm and relaxed", 'neutral'),
        ("I'm sad today", 'sad'),
    ]
    
    for message, expected_food_mood in test_messages:
        result = analyzer.detect_mood(message)
        food_mood = result.get('food_mood', 'MISSING')
        status = "✓" if food_mood == expected_food_mood else "✗"
        print(f"  {status} '{message}'")
        print(f"     → mood: {result.get('mood'):12} | food_mood: {food_mood:10} (expected: {expected_food_mood})")
    
    # Test 3: Backward compatibility
    print("\n[Test 3] Backward compatibility (existing fields present):")
    result = analyzer.detect_mood("feeling great!")
    required_fields = ['mood', 'confidence', 'method', 'food_mood']
    present = [f for f in required_fields if f in result]
    status = "✓" if len(present) == len(required_fields) else "✗"
    print(f"  {status} All required fields present: {present}")
    print(f"     Result: {result}")
    
    # Test 4: Error handling
    print("\n[Test 4] Error handling (defaults to neutral):")
    try:
        result = analyzer.map_to_food_mood(None)  # None should be handled gracefully
        print(f"  ✓ None input handled: {result}")
    except:
        print(f"  ✗ Exception on None input (should default to neutral)")
    
    try:
        result = analyzer.map_to_food_mood("")
        print(f"  ✓ Empty string handled: {result}")
    except:
        print(f"  ✗ Exception on empty string")
    
    print("\n" + "=" * 70)
    print("All tests completed!")
    print("=" * 70)

if __name__ == "__main__":
    test_food_mood_mapping()
