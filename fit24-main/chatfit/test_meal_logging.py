#!/usr/bin/env python3
"""
Test script to verify meal logging from text works
"""
import sys
import os
import json
import asyncio

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_meal_logging():
    """Test that meal logging from text works"""

    print("Testing meal logging from text...")

    # Import the server module
    try:
        import server
        print("✅ Server module imported successfully")
    except Exception as e:
        print(f"❌ Failed to import server: {e}")
        return

    # Test data - simulate a message with meal
    test_data = {
        "user_id": "test-user-123",
        "goal_id": "550e8400-e29b-41d4-a716-446655440000",  # Use a proper UUID format
        "message": "I just ate a delicious pizza with extra cheese",
        "conversation_data": {}
    }

    try:
        # Mock the goal lookup since we don't have a real goal
        from unittest.mock import patch, MagicMock

        # Create a mock goal
        mock_goal = MagicMock()
        mock_goal.id = "550e8400-e29b-41d4-a716-446655440000"
        mock_goal.notes = '{"target_calories": 2000, "type": "weight_loss"}'
        mock_goal.weight_kg = 70
        mock_goal.target_weight_kg = 65

        with patch('server.SessionLocal') as mock_session:
            mock_session_instance = MagicMock()
            mock_session.return_value = mock_session_instance

            # Mock the query for goal
            mock_query = MagicMock()
            mock_session_instance.query.return_value.filter.return_value.first.return_value = mock_goal

            # Mock user creation/lookup
            mock_user = MagicMock()
            mock_user.id = "test-user-uuid"
            with patch('server.get_or_create_user', return_value=mock_user):
                # Mock meal query to return empty list initially
                mock_meal_query = MagicMock()
                mock_meal_query.all.return_value = []
                mock_session_instance.query.return_value.filter.return_value.all.return_value = []

                # Call the goal_chat function
                result = await server.goal_chat(test_data)

                print(f"Response: {result.get('response', 'No response')[:200]}...")

                # Check if meal was detected
                if result.get('meal_detected'):
                    print("✅ Meal was detected")
                else:
                    print("❌ Meal was not detected")

                # Check if meal was logged by checking if add was called on session
                if mock_session_instance.add.called:
                    print("✅ Meal was added to database")
                    added_object = mock_session_instance.add.call_args[0][0]
                    print(f"   Meal name: {added_object.meal_name}")
                    print(f"   Meal type: {added_object.meal_type}")
                    print(f"   Calories: {added_object.calories}")
                else:
                    print("❌ Meal was not added to database")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_meal_logging())