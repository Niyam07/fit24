"""
Comprehensive validation that SentimentAnalyzer modifications don't break existing code
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.sentiment_analyzer import SentimentAnalyzer

def test_backward_compatibility():
    """Ensure existing code patterns still work"""
    
    analyzer = SentimentAnalyzer()
    
    print("=" * 70)
    print("Testing Backward Compatibility")
    print("=" * 70)
    
    # Test existing code patterns
    test_messages = [
        "I'm feeling great today!",
        "I'm really tired",
        "I'm so stressed",
        "feeling calm",
        "I'm sad",
    ]
    
    print("\n[Test 1] Existing call patterns work:")
    for message in test_messages:
        result = analyzer.detect_mood(message)
        
        # These were the original patterns, should still work
        mood = result.get('mood')
        confidence = result.get('confidence')
        method = result.get('method')
        
        if mood and confidence and method:
            print(f"  ✓ '{message}'")
            print(f"    → mood={mood}, confidence={confidence}, method={method}")
        else:
            print(f"  ✗ Missing required fields in: {result}")
    
    print("\n[Test 2] New field doesn't break unpacking:")
    result = analyzer.detect_mood("feeling happy")
    
    # Try to access with .get() pattern (backward compatible)
    mood = result.get('mood')
    food_mood = result.get('food_mood')
    
    if mood and food_mood:
        print(f"  ✓ Can access both mood and food_mood")
        print(f"    → mood={mood}, food_mood={food_mood}")
    else:
        print(f"  ✗ Cannot access fields")
    
    print("\n[Test 3] extract_meal still works (unchanged):")
    result = analyzer.extract_meal("I had pizza for lunch")
    if result.get('found'):
        print(f"  ✓ extract_meal works: {result.get('meal')}")
    else:
        print(f"  ✗ extract_meal broken: {result}")
    
    print("\n[Test 4] analyze_message_intent still works (unchanged):")
    result = analyzer.analyze_message_intent("Hi, how are you?")
    if 'intents' in result:
        print(f"  ✓ analyze_message_intent works: {result.get('intents')}")
    else:
        print(f"  ✗ analyze_message_intent broken")
    
    print("\n[Test 5] New map_to_food_mood method:")
    mappings = [
        ('happy', 'happy'),
        ('tired', 'bored'),
        ('stressed', 'stressed'),
    ]
    
    for mood, expected_food_mood in mappings:
        result = analyzer.map_to_food_mood(mood)
        if result == expected_food_mood:
            print(f"  ✓ {mood} → {result}")
        else:
            print(f"  ✗ {mood} → {result} (expected {expected_food_mood})")
    
    print("\n" + "=" * 70)
    print("Backward Compatibility Check Complete!")
    print("=" * 70)

if __name__ == "__main__":
    test_backward_compatibility()
