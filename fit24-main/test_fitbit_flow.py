"""
FITBIT DATA FLOW TEST SCRIPT
============================
Tests the complete flow from OAuth to data display
"""

import os
import sys
import asyncio
import json
from datetime import datetime, timezone
from typing import Optional

try:
    import redis
    import redis.asyncio as redis_async
except ImportError:
    print("Redis package not installed. Install with: pip install redis")
    sys.exit(1)


async def test_flow():
    """Test the complete Fitbit data flow."""
    print("=" * 70)
    print("FITBIT DATA FLOW TEST")
    print("=" * 70)
    
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Step 1: Check Redis
    print("\n[STEP 1] Checking Redis Connection")
    try:
        r = redis_async.from_url(redis_url)
        pong = await r.ping()
        if pong:
            print("✓ Redis connection: OK")
        else:
            print("✗ Redis connection failed")
            return False
    except Exception as e:
        print(f"✗ Redis error: {e}")
        return False
    
    # Step 2: Check for user tokens
    print("\n[STEP 2] Checking for Stored Fitbit Tokens")
    cursor = 0
    token_keys = []
    
    while True:
        cursor, keys = await r.scan(cursor=cursor, match="fitbit:user_tokens:*", count=100)
        token_keys.extend(keys)
        if cursor == 0:
            break
    
    if not token_keys:
        print("⚠️ No user token records found")
        print("   → User must complete Fitbit OAuth first")
        print("\n   TO TEST:")
        print("   1. Start the backend: python -m uvicorn chatfit.server:app --reload")
        print("   2. Start the frontend: npm run dev")
        print("   3. Click 'Connect Fitbit' button")
        print("   4. Complete OAuth flow")
        print("   5. Run this script again")
        await r.close()
        return False
    
    print(f"✓ Found {len(token_keys)} user token record(s):")
    
    # Step 3: Verify token structure
    print("\n[STEP 3] Verifying Token Structure")
    user_id = None
    
    for key in token_keys[:1]:  # Test first key
        raw_key = key.decode('utf-8') if isinstance(key, bytes) else key
        user_id = raw_key.split(":")[-1]
        
        value = await r.get(key)
        try:
            data = json.loads(value)
            
            # Check required fields
            has_access = "access_token" in data
            has_refresh = "refresh_token" in data
            has_expires = "expires_at" in data
            
            print(f"\n  Key: {raw_key}")
            print(f"  • Has access_token: {'✓' if has_access else '✗'}")
            print(f"  • Has refresh_token: {'✓' if has_refresh else '✗'}")
            print(f"  • Has expires_at: {'✓' if has_expires else '✗'}")
            
            if has_expires:
                try:
                    expires_at = datetime.fromisoformat(data["expires_at"])
                    now = datetime.now(timezone.utc)
                    if expires_at > now:
                        remaining = int((expires_at - now).total_seconds())
                        print(f"  • Token valid for: {remaining} seconds")
                    else:
                        print(f"  • Token EXPIRED")
                except Exception as e:
                    print(f"  • Error parsing expiry: {e}")
            
            if not (has_access and has_refresh and has_expires):
                print("  ✗ Missing required token fields!")
                await r.close()
                return False
            
        except Exception as e:
            print(f"  ✗ Error parsing token data: {e}")
            await r.close()
            return False
    
    # Step 4: Check for latest data
    print("\n[STEP 4] Checking for Latest Synced Data")
    latest_data = await r.get("latest_fitbit_data")
    
    if latest_data:
        try:
            data = json.loads(latest_data)
            print("✓ Found 'latest_fitbit_data' in Redis:")
            print(f"  • Steps: {data.get('steps', 'N/A')}")
            print(f"  • Heart Rate: {data.get('heart_rate', 'N/A')} bpm")
            print(f"  • Sleep: {data.get('sleep', 'N/A')} minutes")
            print(f"  • Timestamp: {data.get('timestamp', 'N/A')}")
            
            if data.get('steps') is None or data.get('heart_rate') is None:
                print("\n  ⚠️ Data may not have been synced yet")
                print("     → Frontend should call: GET /fitbit/sync-stored?user_id=" + user_id)
        except Exception as e:
            print(f"✗ Error parsing latest data: {e}")
    else:
        print("⚠️ No 'latest_fitbit_data' found in Redis")
        print("   → This is normal if sync hasn't been called yet")
        print("   → Frontend will call /fitbit/sync-stored after connecting")
    
    await r.close()
    
    # Step 5: Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    print(f"""
✓ Redis: Connected
✓ User tokens: Stored (user_id: {user_id})
✓ Token structure: Valid
{'✓' if latest_data else '⚠️'} Latest data: {'Found' if latest_data else 'Not synced yet'}

NEXT STEPS:
1. Open the frontend at http://localhost:5173
2. If Fitbit is connected, you should see:
   - "Fitbit Connected" indicator
   - Steps, Heart Rate, Sleep in the Metrics Panel
3. If not showing:
   - Check browser console (F12) for errors
   - Look for "Syncing Fitbit data" or "Fitbit sync successful" messages
   - Check that MetricsPanel component received the data

DATA FLOW:
  OAuth callback → Tokens in Redis → Frontend detects connection
  → Frontend calls /fitbit/sync-stored → Data displayed in UI
  → Data auto-refreshes every 5 minutes
""")
    
    return True


if __name__ == "__main__":
    try:
        success = asyncio.run(test_flow())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
