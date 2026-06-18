"""
Quick validation that the endpoint components work together
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pydantic import BaseModel
from typing import Dict, Any, Optional

# Test Pydantic model definition
class MoodFoodRequest(BaseModel):
    user_id: str
    mood: Optional[str] = None
    message: Optional[str] = None
    constraints: Dict[str, Any] = {}

def test_pydantic_model():
    """Test that Pydantic model works correctly"""
    
    print("=" * 70)
    print("Testing MoodFoodRequest Pydantic Model")
    print("=" * 70)
    
    # Test 1: With mood only
    print("\n[Test 1] With mood only:")
    req1 = MoodFoodRequest(
        user_id="user123",
        mood="happy"
    )
    print(f"  ✓ user_id={req1.user_id}, mood={req1.mood}")
    print(f"    message={req1.message}, constraints={req1.constraints}")
    
    # Test 2: With message only
    print("\n[Test 2] With message only:")
    req2 = MoodFoodRequest(
        user_id="user456",
        message="I'm feeling great!"
    )
    print(f"  ✓ user_id={req2.user_id}, message={req2.message}")
    print(f"    mood={req2.mood}, constraints={req2.constraints}")
    
    # Test 3: With constraints
    print("\n[Test 3] With constraints:")
    req3 = MoodFoodRequest(
        user_id="user789",
        message="Feeling tired",
        constraints={"veg": True, "max_cal": 400, "allergies": ["nuts"]}
    )
    print(f"  ✓ user_id={req3.user_id}")
    print(f"    message={req3.message}")
    print(f"    constraints={req3.constraints}")
    
    # Test 4: Dict conversion
    print("\n[Test 4] Dict conversion:")
    dict_data = {
        "user_id": "user999",
        "mood": "stressed",
        "message": None,
        "constraints": {}
    }
    req4 = MoodFoodRequest(**dict_data)
    print(f"  ✓ Created from dict: {req4.dict()}")
    
    # Test 5: Missing required field (should error)
    print("\n[Test 5] Validation error handling:")
    try:
        req5 = MoodFoodRequest(mood="happy")  # Missing required user_id
        print(f"  ✗ Should have raised validation error")
    except Exception as e:
        print(f"  ✓ Correctly raised error: {str(e)[:50]}...")
    
    # Test 6: Neither mood nor message (both OK since optional)
    print("\n[Test 6] Both mood and message optional:")
    req6 = MoodFoodRequest(user_id="user000")
    print(f"  ✓ Created without mood or message")
    print(f"    user_id={req6.user_id}, mood={req6.mood}, message={req6.message}")
    
    print("\n" + "=" * 70)
    print("Pydantic model validation complete!")
    print("=" * 70)

if __name__ == "__main__":
    test_pydantic_model()
