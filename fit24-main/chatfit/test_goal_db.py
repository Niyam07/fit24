#!/usr/bin/env python3
from db import SessionLocal
from models import UserGoal, User
import uuid
from server import get_or_create_user

# Test creating a goal directly in the database
session = SessionLocal()
try:
    # Create or get user
    user_id = "test_user_123"
    user = get_or_create_user(session, user_id)
    session.commit()  # Commit the user creation

    # Create a goal
    goal = UserGoal(
        id=str(uuid.uuid4()),
        user_id=user.id,
        height_cm=170.0,
        weight_kg=70.0,
        target_weight_kg=65.0,
        bmi=24.2,
        notes='{"name": "Test Goal", "type": "weight_loss"}'
    )

    session.add(goal)
    session.commit()

    print("✅ Goal created successfully!")
    print(f"Goal ID: {goal.id}")
    print(f"User ID: {goal.user_id}")

except Exception as e:
    session.rollback()
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    session.close()