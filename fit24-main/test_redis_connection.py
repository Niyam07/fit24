"""
Redis Connection Checker
Tests connection to Redis server
"""
import os
import sys
import asyncio
from typing import Optional

try:
    import redis
    import redis.asyncio as redis_async
except ImportError:
    print("Redis package not installed. Install with: pip install redis")
    sys.exit(1)


def check_sync_redis():
    """Check synchronous Redis connection."""
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    print(f"\n[SYNC] Testing Redis connection at: {redis_url}")
    
    try:
        r = redis.from_url(redis_url)
        pong = r.ping()
        if pong:
            print("✓ SYNC Connection successful!")
            print(f"  Response: {pong}")
            
            # Try to set and get a test value
            r.set("test_key", "test_value", ex=10)
            value = r.get("test_key")
            print(f"✓ SET/GET test successful: {value}")
            
            # Get Redis server info
            info = r.info()
            print(f"✓ Redis Server Version: {info.get('redis_version', 'Unknown')}")
            print(f"✓ Used Memory: {info.get('used_memory_human', 'Unknown')}")
            
            r.close()
            return True
        else:
            print("✗ SYNC Connection failed: No response from ping")
            return False
    except redis.ConnectionError as e:
        print(f"✗ SYNC Connection Error: {e}")
        return False
    except Exception as e:
        print(f"✗ SYNC Unexpected Error: {type(e).__name__}: {e}")
        return False


async def check_async_redis():
    """Check asynchronous Redis connection."""
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    print(f"\n[ASYNC] Testing Redis connection at: {redis_url}")
    
    try:
        r = redis_async.from_url(redis_url)
        pong = await r.ping()
        if pong:
            print("✓ ASYNC Connection successful!")
            print(f"  Response: {pong}")
            
            # Try to set and get a test value
            await r.set("async_test_key", "async_test_value", ex=10)
            value = await r.get("async_test_key")
            print(f"✓ SET/GET test successful: {value}")
            
            # Get Redis server info
            info = await r.info()
            print(f"✓ Redis Server Version: {info.get('redis_version', 'Unknown')}")
            print(f"✓ Connected Clients: {info.get('connected_clients', 'Unknown')}")
            
            await r.close()
            return True
        else:
            print("✗ ASYNC Connection failed: No response from ping")
            return False
    except redis.ConnectionError as e:
        print(f"✗ ASYNC Connection Error: {e}")
        return False
    except Exception as e:
        print(f"✗ ASYNC Unexpected Error: {type(e).__name__}: {e}")
        return False


async def main():
    """Run all tests."""
    print("=" * 60)
    print("Redis Connection Checker")
    print("=" * 60)
    
    # Check environment
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    print(f"\nRedis URL: {redis_url}")
    
    # Test sync connection
    sync_result = check_sync_redis()
    
    # Test async connection
    async_result = await check_async_redis()
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary:")
    print(f"  Sync Connection:  {'✓ OK' if sync_result else '✗ FAILED'}")
    print(f"  Async Connection: {'✓ OK' if async_result else '✗ FAILED'}")
    print("=" * 60)
    
    if not (sync_result and async_result):
        print("\n⚠️  Some connections failed. Make sure Redis is running:")
        print("   Windows (WSL): wsl redis-server")
        print("   Docker: docker run -d -p 6379:6379 redis")
        print("   Or install from: https://github.com/microsoftarchive/redis/releases")
        return False
    
    return True


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
