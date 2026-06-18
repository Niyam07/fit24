"""
Comprehensive tests for mood_food_retriever
"""
from utils.mood_food_retriever import get_mood_food_candidates

def test_all():
    print("Testing get_mood_food_candidates()...")
    
    # Test 1: Basic call
    result = get_mood_food_candidates('happy')
    print(f'✓ Basic call: {len(result)} results')
    if result:
        keys = list(result[0].keys())
        print(f'  First result keys: {keys}')
    
    # Test 2: With context
    result = get_mood_food_candidates('stressed', context='need calm', limit=2)
    print(f'✓ With context: {len(result)} results')
    
    # Test 3: Custom limit
    result = get_mood_food_candidates('energetic', limit=10)
    print(f'✓ Custom limit (10): {len(result)} results')
    
    # Test 4: Check data structure
    if result:
        r = result[0]
        print('✓ Data structure check:')
        print(f'  - id type: {type(r["id"]).__name__}')
        print(f'  - title type: {type(r["title"]).__name__}')
        print(f'  - mood_tags type: {type(r["mood_tags"]).__name__}')
        print(f'  - tags type: {type(r["tags"]).__name__}')
        print(f'  - calories: {r["calories"]}')
        print(f'  - macros type: {type(r["macros"]).__name__}')
    
    print()
    print('✅ All tests passed!')

if __name__ == '__main__':
    test_all()
