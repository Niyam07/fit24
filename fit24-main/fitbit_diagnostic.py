"""
Fitbit Data Flow Diagnostic
Checks if Fitbit data is being properly synced and stored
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


async def check_fitbit_data_in_redis():
    """Check if there's any Fitbit data stored in Redis."""
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    print(f"\n[REDIS DATA CHECK] Looking for Fitbit data at: {redis_url}")
    
    try:
        r = redis_async.from_url(redis_url)
        
        # Look for all fitbit-related keys
        cursor = 0
        all_keys = []
        
        while True:
            cursor, keys = await r.scan(cursor=cursor, match="fitbit*", count=100)
            all_keys.extend(keys)
            if cursor == 0:
                break
        
        if not all_keys:
            print("❌ No 'fitbit*' keys found in Redis")
        else:
            print(f"✓ Found {len(all_keys)} keys starting with 'fitbit':")
            for key in all_keys[:10]:  # Show first 10
                print(f"  - {key}")
        
        # Look for user token keys
        cursor = 0
        token_keys = []
        
        while True:
            cursor, keys = await r.scan(cursor=cursor, match="fitbit:user_tokens:*", count=100)
            token_keys.extend(keys)
            if cursor == 0:
                break
        
        if token_keys:
            print(f"\n✓ Found {len(token_keys)} user token records:")
            for key in token_keys[:5]:
                value = await r.get(key)
                try:
                    data = json.loads(value)
                    has_access = "access_token" in data
                    has_refresh = "refresh_token" in data
                    expires_at = data.get("expires_at", "unknown")
                    print(f"  - {key}")
                    print(f"    • Has access_token: {has_access}")
                    print(f"    • Has refresh_token: {has_refresh}")
                    print(f"    • Expires at: {expires_at}")
                except Exception as e:
                    print(f"  - {key} (error parsing: {e})")
        else:
            print("\n❌ No user token records found")
        
        # Check for latest_fitbit data
        latest_data = await r.get("latest_fitbit_data")
        if latest_data:
            print(f"\n✓ Found 'latest_fitbit_data' in Redis")
            try:
                data = json.loads(latest_data)
                print(f"  • Steps: {data.get('steps', 'N/A')}")
                print(f"  • Heart Rate: {data.get('heart_rate', 'N/A')}")
                print(f"  • Sleep: {data.get('sleep', 'N/A')}")
                print(f"  • Timestamp: {data.get('timestamp', 'N/A')}")
            except Exception as e:
                print(f"  Error parsing data: {e}")
        else:
            print("\n❌ No 'latest_fitbit_data' found in Redis")
        
        await r.close()
        
    except Exception as e:
        print(f"✗ Redis connection error: {e}")


async def check_frontend_api_calls():
    """Analyze what the frontend should be calling."""
    print("\n[FRONTEND API FLOW]")
    print("""
Expected flow:
1. User clicks "Connect Fitbit" → GET /fitbit/login
2. OAuth redirect to callback → GET /fitbit/callback?code=...
3. Callback exchanges code → Tokens stored in Redis with key "fitbit:user_tokens:{user_id}"
4. Frontend polls → GET /fitbit/whoami?user_id=...
5. Frontend syncs → GET /fitbit/sync-stored?user_id=...
6. Data returned → Frontend displays metrics

Current issues to check:
1. Are user_id and tokens being properly stored in Redis?
2. Is the frontend getting the user_id from OAuth callback?
3. Is the frontend passing user_id to sync-stored endpoint?
4. Is the sync-stored endpoint returning data with proper structure?
5. Is the frontend properly parsing and displaying the returned data?
""")


async def check_redis_structure():
    """Check the overall Redis structure."""
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    print(f"\n[REDIS STRUCTURE CHECK]")
    
    try:
        r = redis_async.from_url(redis_url)
        
        info = await r.info()
        print(f"✓ Redis Server Info:")
        print(f"  • Version: {info.get('redis_version', 'Unknown')}")
        print(f"  • Used Memory: {info.get('used_memory_human', 'Unknown')}")
        print(f"  • Connected Clients: {info.get('connected_clients', 'Unknown')}")
        print(f"  • Total Keys: {info.get('db0', {}).get('keys', 'Unknown') if 'db0' in info else 'Unknown'}")
        
        # Count all keys
        dbsize = await r.dbsize()
        print(f"  • Total Database Size: {dbsize} keys")
        
        # Show all keys with their types
        cursor = 0
        key_types = {}
        
        while True:
            cursor, keys = await r.scan(cursor=cursor, count=100)
            for key in keys:
                key_type = await r.type(key)
                if key_type not in key_types:
                    key_types[key_type] = []
                key_types[key_type].append(key)
            if cursor == 0:
                break
        
        print(f"\n✓ Keys by type:")
        for key_type, keys in key_types.items():
            print(f"  • {key_type}: {len(keys)} keys")
            if key_type == "string" and "fitbit" in str(keys):
                for k in keys[:3]:
                    if "fitbit" in k:
                        print(f"    - {k}")
        
        await r.close()
        
    except Exception as e:
        print(f"✗ Error: {e}")


async def main():
    """Run all diagnostics."""
    print("=" * 70)
    print("FITBIT DATA FLOW DIAGNOSTIC")
    print("=" * 70)
    
    # Check Redis connection
    try:
        r = redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
        if not r.ping():
            print("✗ Redis connection failed")
            return False
        r.close()
        print("✓ Redis connection: OK")
    except Exception as e:
        print(f"✗ Redis error: {e}")
        return False
    
    # Run all checks
    await check_fitbit_data_in_redis()
    await check_redis_structure()
    await check_frontend_api_calls()
    
    print("\n" + "=" * 70)
    print("TROUBLESHOOTING STEPS:")
    print("=" * 70)
    print("""
1. Verify Fitbit OAuth callback is being called:
   - Check browser console for network requests to /fitbit/callback
   - Check server logs for "SECURE FITBIT TOKEN EXCHANGE" message
   
2. Verify tokens are being stored:
   - Run: redis-cli KEYS 'fitbit:user_tokens:*'
   - Should show at least one key if user connected
   
3. Verify frontend is getting user_id:
   - Check localStorage in browser DevTools
   - Look for 'fitbit_user_id' key
   - Check sessionStorage for 'fitbit_oauth_user_id'
   
4. Verify sync endpoint is being called:
   - Check browser network tab for GET /fitbit/sync-stored?user_id=...
   - Check server logs for "sync - using uid:" message
   
5. Verify sync returns data:
   - Check network response for /fitbit/sync-stored
   - Should contain 'steps', 'heart_rate', 'sleep' fields
   
6. Verify frontend displays data:
   - Check React state in DevTools
   - Look for 'steps', 'heartRate', 'sleep' in conversationData
   - Check MetricsPanel component props
""")
    
    return True


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
