"""
Test script for mood_food_retriever.py
"""
import sys
import os

# Add chatfit to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.mood_food_retriever import get_mood_food_candidates

def test_retriever():
    """Test mood food retriever"""
    
    print("=" * 60)
    print("Testing Mood Food Retriever")
    print("=" * 60)
    
    # Test 1: Happy mood with no context
    print("\n[Test 1] Happy mood (no context):")
    results = get_mood_food_candidates(mood="happy", limit=3)
    print(f"Found {len(results)} results")
    for r in results:
        print(f"  - {r['title']} (moods: {r['mood_tags']})")
    
    # Test 2: Stressed mood with context
    print("\n[Test 2] Stressed mood (with context):")
    results = get_mood_food_candidates(
        mood="stressed",
        context="need something calming",
        limit=3
    )
    print(f"Found {len(results)} results")
    for r in results:
        print(f"  - {r['title']} (moods: {r['mood_tags']})")
    
    # Test 3: Tired mood
    print("\n[Test 3] Tired mood:")
    results = get_mood_food_candidates(
        mood="tired",
        context="energy boost",
        limit=5
    )
    print(f"Found {len(results)} results")
    for r in results:
        print(f"  - {r['title']} (calories: {r['calories']})")
    
    # Test 4: Unknown mood (should still work)
    print("\n[Test 4] Unknown mood:")
    results = get_mood_food_candidates(mood="mysterious", limit=2)
    print(f"Found {len(results)} results")
    for r in results:
        print(f"  - {r['title']}")
    
    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)

if __name__ == "__main__":
    test_retriever()
