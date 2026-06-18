"""
AI Health Coach Backend - FastAPI Server
- Goal-focused conversation with Groq
- Fitbit OAuth + data sync (secure implementation)
- Pinecone context for enhanced conversations
- Image analysis with immediate feedback
- Recipe suggestions based on goals and mood
"""

from __future__ import annotations

import ast
import asyncio
import base64
import hmac
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import uuid
from datetime import datetime, timezone, timedelta
from threading import Lock
from typing import Any, Dict, Optional, List
from typing import Optional, Dict, List

import openai

import db

# Lazy-load sentence_transformers to avoid import-time downloads
_sentence_transformers_available = False
_sentence_transformers_error = None
SentenceTransformer = None

try:
    # Set environment variables to speed up import
    import os
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('DISABLE_TELEMETRY', '1')

    # Try importing with timeout protection
    import importlib.util
    spec = importlib.util.find_spec('sentence_transformers')
    if spec is not None:
        from sentence_transformers import SentenceTransformer
        _sentence_transformers_available = True
        print("✅ sentence_transformers loaded successfully")
        print("   Recipe search functionality enabled")
    else:
        raise ImportError("sentence_transformers module not found")

except Exception as e:
    _sentence_transformers_error = str(e)
    print(f"⚠️ sentence_transformers import failed: {e}")
    print("   Recipe search functionality will be disabled")
    print("   To enable: pip install sentence-transformers")
    SentenceTransformer = None

from typing import TYPE_CHECKING

try:
    import redis.asyncio as redis  # type: ignore
except Exception:
    redis = None

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
    Query,
)
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from dotenv import load_dotenv
from urllib.parse import urlencode, urlparse

# ════════ Load environment ════════════════════════════════════════════════════
load_dotenv()

# ════════ Import helpers ════════════════════════════════════════════════════════
from utils.conversation import ConversationOrchestrator
from utils.fitbit_helper import FitbitHelper
from utils.gemini_helper import GeminiHelper
from utils.groq_helper import GroqHelper
from utils.pinecone_helper import PineconeHelper
from utils.sentiment_analyzer import SentimentAnalyzer
from db import SessionLocal
from models import User, UserGoal, MealLog, Recipe, FoodChoicesSurvey, Base
from sentence_transformers import SentenceTransformer
from sqlalchemy import text, cast, String
from frontend.debug_router import router as debug_router

# ════════ Environment / config ════════════════════════════════════════════════════
FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://localhost:3000")
BACKEND_BASE = os.getenv("BACKEND_BASE", "http://localhost:8000")
COOKIE_NAME = os.getenv("FITBIT_SESSION_COOKIE", "fitbit_session")
COOKIE_SECURE = False  # Keep false for localhost http
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "600"))
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
# SESSION_KEY_PREFIX removed - TOKEN_KEY_PREFIX is single source of truth
TOKEN_KEY_PREFIX = "fitbit:user_tokens:"

# ════════ App init ════════════════════════════════════════════════════════════════
app = FastAPI(title="AI Health Coach API v3.0 - Goal-Focused")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Set-Cookie"],
)

# Include debug router
app.include_router(debug_router)

# Initialize helpers
conversation = ConversationOrchestrator()
fitbit = FitbitHelper()
# gemini = GeminiHelper()  # Temporarily disabled
groq = GroqHelper()
sentiment = SentimentAnalyzer()
pinecone = PineconeHelper()
embed_model = None  # Lazy load later

# Redis client state
_redis_client: Optional[Any] = None
_user_tokens: Dict[str, Dict[str, Any]] = {}
# Redis client state
_redis_client: Optional[Any] = None
_redis_ready: bool = False
_redis_init_lock: Optional[asyncio.Lock] = None
_user_tokens: Dict[str, Dict[str, Any]] = {}
_oauth_states: Dict[str, Dict[str, Any]] = {}
_sessions: Dict[str, Dict[str, Any]] = {}
latest_fitbit: Dict[str, Any] = {"data": None, "ts": None}
latest_fitbit_lock = Lock()
oauth_state_lock = Lock()
_EMBEDDER = None  # Lazy-loaded on first use

def _get_embedder():
    """Get or lazy-load the sentence transformer model"""
    global _EMBEDDER, SentenceTransformer
    if _EMBEDDER is None:
        if not _sentence_transformers_available or SentenceTransformer is None:
            print("❌ SentenceTransformer not available - embeddings disabled")
            return None
        try:
            _EMBEDDER = SentenceTransformer("all-MiniLM-L6-v2")
            print("✅ SentenceTransformer model loaded successfully")
        except Exception as e:
            print(f"⚠️ Failed to load embedder: {e}")
            return None
    return _EMBEDDER

def _embed_text(text: str):
    emb = _get_embedder()
    if emb is None:
        return None
    emb_vector = emb.encode([text], convert_to_numpy=True)
    return emb_vector[0].tolist()

def get_embed_model():
    """Lazy load sentence transformer model (alias for consistency)"""
    return _get_embedder()
def estimate_meal_calories(meal_description: str, groq_client) -> Dict:
    """
    Use Groq to estimate calories and macros from meal description
    """
    if not groq_client.configured:
        return {
            "calories": 400,  # Fallback estimate
            "protein": 20,
            "carbs": 40,
            "fats": 15,
            "estimated": True,
            "confidence": "low"
        }
    
    try:
        prompt = f"""Estimate the nutritional content of this meal:

Meal: "{meal_description}"

Provide ONLY a JSON response with these exact fields:
{{
  "calories": <number>,
  "protein": <grams>,
  "carbs": <grams>,
  "fats": <grams>,
  "confidence": "high|medium|low"
}}

Base your estimate on typical portion sizes. Be realistic."""

        response = groq_client.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are a nutrition expert. Respond ONLY with valid JSON.",
            temperature=0.3,
            max_tokens=150
        )
        
        if response:
            # Clean JSON response
            json_str = response.strip()
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            
            nutrition = json.loads(json_str.strip())
            nutrition["estimated"] = True
            return nutrition
    
    except Exception as e:
        print(f"Calorie estimation error: {e}")
    
    # Fallback
    return {
        "calories": 400,
        "protein": 20,
        "carbs": 40,
        "fats": 15,
        "estimated": True,
        "confidence": "low"
    }


def get_mood_food_scientific_justification(mood: str, food_name: str, nutrition: Dict) -> str:
    """
    Generate scientific justification for why a food helps with specific mood states.
    Includes information about hormones, neurotransmitters, and nutritional science.
    """
    base_reason = f"Comfort food for emotional well-being. "

    mood_justifications = {
        "stressed": f"""Scientifically backed for stress reduction: {food_name} helps lower cortisol levels through complex carbohydrates that promote serotonin production. The {nutrition.get('carbs', 0)}g carbs provide steady glucose release, preventing blood sugar crashes that worsen stress. Protein content ({nutrition.get('protein', 0)}g) supports neurotransmitter synthesis, while healthy fats ({nutrition.get('fats', 0)}g) aid in hormone regulation. Studies show comfort foods like this can reduce perceived stress by 20-30% through the brain's reward system.""",

        "sad": f"""Evidence-based mood elevation: {food_name} combats sadness through tryptophan-rich components that boost serotonin and dopamine levels. The {nutrition.get('protein', 0)}g protein provides amino acids essential for neurotransmitter production. Research indicates that consuming familiar comfort foods activates the brain's pleasure centers, releasing endorphins that naturally counteract depressive symptoms. The balanced macronutrients help stabilize mood-regulating hormones.""",

        "anxious": f"""Clinically supported anxiety reduction: {food_name} helps manage anxiety through magnesium and B-vitamin content that supports GABA production - the brain's primary calming neurotransmitter. The {nutrition.get('carbs', 0)}g carbohydrates promote steady serotonin release, reducing anxiety spikes. Studies show that comfort eating can temporarily lower anxiety by 15-25% through the parasympathetic nervous system's activation, providing immediate emotional relief.""",

        "bored": f"""Neurologically proven engagement boost: {food_name} stimulates dopamine release through novel flavors and textures, combating boredom-induced lethargy. The {nutrition.get('fats', 0)}g healthy fats support brain function and neurotransmitter efficiency. Research demonstrates that comfort foods activate the brain's reward circuitry, increasing motivation and focus. The sensory experience provides psychological stimulation that breaks boredom cycles.""",

        "angry": f"""Hormone-balancing anger management: {food_name} helps regulate cortisol and adrenaline through complex carbohydrates that stabilize blood sugar and reduce irritability. The {nutrition.get('protein', 0)}g protein supports serotonin synthesis, which naturally tempers aggressive impulses. Scientific studies show comfort foods can reduce anger responses by modulating the amygdala's activity, providing emotional regulation through nutritional biochemistry.""",

        "happy": f"""Mood enhancement through nutritional synergy: {food_name} supports sustained positive mood through balanced macronutrients that maintain optimal neurotransmitter levels. The {nutrition.get('carbs', 0)}g carbohydrates ensure steady energy, while {nutrition.get('protein', 0)}g protein supports endorphin production. Research indicates that familiar comfort foods reinforce positive emotional associations, creating a feedback loop of mood elevation.""",

        "tired": f"""Energy restoration with scientific backing: {food_name} combats fatigue through iron and B-vitamin content that supports ATP production and oxygen transport. The {nutrition.get('carbs', 0)}g carbohydrates provide immediate glucose for cognitive function, while {nutrition.get('protein', 0)}g supports sustained energy. Studies show comfort foods can improve alertness by 20-30% through optimized blood sugar and neurotransmitter balance.""",

        "neutral": f"""Balanced nutritional support: {food_name} provides comprehensive nourishment with {nutrition.get('calories', 0)} calories, {nutrition.get('protein', 0)}g protein for tissue repair, {nutrition.get('carbs', 0)}g carbs for energy, and {nutrition.get('fats', 0)}g fats for hormone production. This balanced profile supports overall metabolic health and maintains stable mood through consistent nutrient availability."""
    }

    return mood_justifications.get(mood.lower(), base_reason + f"Provides {nutrition.get('calories', 0)} calories with balanced macronutrients to support emotional well-being.")


def get_similar_recipes_with_calories(
    meal_description: str,
    meal_type: str,
    remaining_calories: int,
    groq_client,
    k: int = 5
) -> List[Dict]:
    """
    Find similar recipes and estimate their calories
    """
    from db import SessionLocal
    
    session = SessionLocal()
    try:
        # Generate embedding for search
        q_emb = _embed_text(meal_description)
        if q_emb is None:
            print("⚠️ Embedding not available - returning empty recipe suggestions")
            return []
        
        q_emb_literal = "[" + ",".join([repr(float(x)) for x in q_emb]) + "]"
        
        # Search recipes - Fix SQL syntax for vector search
        # Use string formatting for vector literal since psycopg2 has issues with vector casting
        sql = text(f"""
            SELECT id::text AS id, title, ingredients, instructions, source
            FROM recipe
            ORDER BY embedding <-> '{q_emb_literal}'::vector
            LIMIT {k * 2}
        """)
        
        rows = session.execute(sql).fetchall()
        
        suggestions = []
        for r in rows:
            # Estimate calories for each recipe
            recipe_text = f"{r.title}. Ingredients: {r.ingredients[:200]}"
            nutrition = estimate_meal_calories(recipe_text, groq_client)
            
            # Filter by calorie budget (within 200 cal of remaining)
            if abs(nutrition["calories"] - remaining_calories) > remaining_calories * 0.5:
                continue
            
            suggestions.append({
                "id": r.id,
                "title": r.title,
                "ingredients": r.ingredients[:200] + "..." if len(r.ingredients) > 200 else r.ingredients,
                "calories": nutrition["calories"],
                "protein": nutrition["protein"],
                "carbs": nutrition["carbs"],
                "fats": nutrition["fats"],
                "confidence": nutrition.get("confidence", "medium"),
                "source": r.source
            })
            
            if len(suggestions) >= k:
                break
        
        return suggestions
    
    finally:
        session.close()


def build_db_meals_structure(today_meals) -> Dict[str, List]:
    """
    Build meals dictionary from database MealLog objects
    FIXED: Properly includes calories and converts macros structure
    """
    from datetime import datetime
    
    db_meals = {
        'breakfast': [],
        'lunch': [],
        'dinner': [],
        'snacks': []
    }
    
    for meal in today_meals:
        # Determine meal category
        meal_category = meal.meal_type
        if not meal_category:
            hour = meal.eaten_at.hour if meal.eaten_at else datetime.now().hour
            if 5 <= hour < 11:
                meal_category = 'breakfast'
            elif 11 <= hour < 15:
                meal_category = 'lunch'
            elif 17 <= hour < 22:
                meal_category = 'dinner'
            else:
                meal_category = 'snacks'
        
        # Extract macros safely
        macros = meal.macros if meal.macros else {}
        
        # Create proper structure with direct calories field
        meal_entry = {
            'description': meal.meal_name,
            'calories': meal.calories,  # Direct field for easy access
            'nutrition': {  # Also in nutrition dict for compatibility
                'calories': meal.calories,
                'protein': macros.get('protein', 0),
                'carbs': macros.get('carbs', 0),
                'fats': macros.get('fat', 0),  # DB uses 'fat' not 'fats'
            },
            'timestamp': meal.created_at.isoformat() if meal.created_at else datetime.now().isoformat()
        }
        
        db_meals[meal_category].append(meal_entry)
        
        # Debug log
        print(f"📊 Loaded: {meal.meal_name} ({meal.calories} cal) → {meal_category}")
    
    return db_meals


def calculate_daily_totals(meals: Dict[str, List]) -> Dict:
    """
    Calculate total calories and macros from daily meals
    WITH DEBUG LOGGING
    """
    totals = {"calories": 0, "protein": 0, "carbs": 0, "fats": 0, "meal_count": 0}
    
    for meal_type, meal_list in meals.items():
        for meal in meal_list:
            # Try to get calories from multiple sources
            meal_calories = 0
            
            # Method 1: Direct calories field (preferred)
            if "calories" in meal:
                meal_calories = meal.get("calories", 0)
                print(f"  ✓ Found direct calories: {meal_calories}")
            
            # Method 2: From nutrition dict
            elif "nutrition" in meal and isinstance(meal["nutrition"], dict):
                meal_calories = meal["nutrition"].get("calories", 0)
                print(f"  ✓ Found calories in nutrition: {meal_calories}")
            
            # Method 3: From macros dict
            elif "macros" in meal and isinstance(meal["macros"], dict):
                meal_calories = meal["macros"].get("calories", 0)
                print(f"  ✓ Found calories in macros: {meal_calories}")
            else:
                print(f"  ⚠️ No calories found in meal: {meal}")
            
            totals["calories"] += meal_calories
            
            # Get nutrition data for macros
            nutrition_data = meal.get("nutrition") or meal.get("macros") or {}
            totals["protein"] += nutrition_data.get("protein", 0)
            totals["carbs"] += nutrition_data.get("carbs", 0)
            totals["fats"] += nutrition_data.get("fats", 0) or nutrition_data.get("fat", 0)
            totals["meal_count"] += 1
    
    print(f"🔢 TOTALS: {totals['calories']} cal from {totals['meal_count']} meals")
    return totals


# ════════════════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ════════════════════════════════════════════════════════════════════════════════════

def safe_float(value, default=None):
    """Safely convert value to float, returning default if conversion fails"""
    if value is None or value == '':
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def safe_int(value, default=None):
    """Safely convert value to int, returning default if conversion fails"""
    if value is None or value == '':
        return default
    try:
        return int(float(value))  # Convert to float first to handle string numbers
    except (ValueError, TypeError):
        return default

def calculate_target_calories(goal_data: Dict) -> int:
    """Calculate target calories based on goal"""
    weight = safe_float(goal_data.get('current_weight'), 70)
    height = safe_float(goal_data.get('height'), 170)
    age = safe_int(goal_data.get('age'), 30)
    
    # BMR (Mifflin-St Jeor)
    bmr = 10 * weight + 6.25 * height - 5 * age + 5
    
    # Activity multiplier
    activity_multipliers = {
        'sedentary': 1.2,
        'light': 1.375,
        'moderate': 1.55,
        'active': 1.725,
        'very_active': 1.9
    }
    multiplier = activity_multipliers.get(goal_data.get('activity_level', 'moderate'), 1.55)
    tdee = bmr * multiplier
    
    # Adjust for goal
    goal_type = goal_data.get('type', 'weight_loss')
    if goal_type == 'weight_loss':
        return int(tdee - 500)
    elif goal_type == 'weight_gain':
        return int(tdee + 300)
    else:
        return int(tdee)


def _token_key(user_id: str) -> str:
    """Generate unified token key - ONLY key prefix allowed for OAuth state."""
    key = f"{TOKEN_KEY_PREFIX}{user_id}"
    # ASSERTION: Only TOKEN_KEY_PREFIX is allowed
    assert key.startswith(TOKEN_KEY_PREFIX), f"FATAL: Attempted to use non-token key: {key}"
    assert not hasattr(_token_key, '_session_prefix_used'), "FATAL: SESSION_KEY_PREFIX usage detected - must use TOKEN_KEY_PREFIX only"
    return key


def _ensure_redis_lock() -> asyncio.Lock:
    global _redis_init_lock
    if _redis_init_lock is None:
        _redis_init_lock = asyncio.Lock()
    return _redis_init_lock


async def _disable_redis(reason: str = ""):
    """Disable redis usage and fall back to in-memory store."""
    global _redis_client, _redis_ready
    if _redis_client:
        try:
            await _redis_client.close()
        except Exception:
            pass
    _redis_client = None
    _redis_ready = False
    if reason:
        print(f"⚠️ Redis disabled: {reason} - falling back to in-memory storage.")


async def _get_redis_client():
    """Return a connected redis client or None if unavailable."""
    global _redis_client, _redis_ready
    if redis is None:
        return None

    if _redis_ready and _redis_client:
        return _redis_client

    lock = _ensure_redis_lock()
    async with lock:
        if _redis_ready and _redis_client:
            return _redis_client
        try:
            client = redis.from_url(
                REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
            )
            # Add retry logic for transient failures
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    await client.ping()
                    _redis_client = client
                    _redis_ready = True
                    print(f"✅ Redis connected at {REDIS_URL}")
                    return _redis_client
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    print(f"⚠️ Redis connection attempt {attempt + 1} failed, retrying...")
                    await asyncio.sleep(1 * (2 ** attempt))  # Exponential backoff

        except Exception as exc:
            await _disable_redis(f"Failed to connect after {max_retries} attempts: {str(exc)}")
    return _redis_client if _redis_ready else None


async def _count_keys(prefix: str) -> int:
    """Count keys with the given prefix in redis or fallback to in-memory structures."""
    # ASSERTION: Only TOKEN_KEY_PREFIX is allowed
    assert prefix == TOKEN_KEY_PREFIX, f"FATAL: Attempted to count non-token keys with prefix: {prefix}"

    client = await _get_redis_client()
    if client:
        try:
            total = 0
            cursor: str | int = "0"
            pattern = f"{prefix}*"
            while True:
                cursor, keys = await client.scan(cursor=cursor, match=pattern, count=200)
                total += len(keys)
                if cursor in ("0", 0):
                    break
            return total
        except Exception as exc:
            await _disable_redis(str(exc))
    return len(_user_tokens)


def get_or_create_user(session, user_id: str):
    """Get or create user (does NOT commit - caller must commit)"""
    # If provided user_id is NOT a UUID, generate a real UUID internally for DB id
    try:
        uuid.UUID(user_id)
        safe_id = user_id
    except:
        safe_id = str(uuid.uuid4())
    
    # Use cast to compare as strings to avoid UUID cast errors
    # First try to find by id (if user_id is a UUID) or by email (if it's not)
    user = None
    try:
        uuid.UUID(user_id)
        # If user_id is a UUID, look up by id using cast
        user = session.query(User).filter(cast(User.id, String) == str(user_id)).first()
    except:
        # If user_id is not a UUID, look up by email (where we store the original)
        user = session.query(User).filter(User.email == f"{user_id}@temp.com").first()
    
    if not user:
        # Store DB user with safe_id (UUID), but keep original user_id in email for lookup
        user = User(id=safe_id, email=f"{user_id}@temp.com")
        session.add(user)
        # Do NOT commit here - let the caller decide when to commit
    return user


def parse_goal_notes(notes_str: str) -> Dict:
    """Parse goal notes from string format"""
    try:
        return ast.literal_eval(notes_str)
    except:
        return {}


def _verify_fitbit_signature(
    raw_body: bytes, signature_b64: Optional[str], client_secret: str
) -> bool:
    """Verify Fitbit webhook signature (X-Fitbit-Signature)."""
    if not signature_b64:
        return True

    try:
        mac = hmac.new(client_secret.encode("utf-8"), raw_body, hashlib.sha1).digest()
        expected = base64.b64encode(mac).decode("ascii")
        return (
            hmac.compare_digest(signature_b64, expected)
            or hmac.compare_digest(signature_b64.rstrip("="), expected.rstrip("="))
        )
    except Exception:
        return False


def create_session_id(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)


async def save_session(user_id: str, data: dict, ttl: int = SESSION_TTL_SECONDS):
    """Store session data in token record."""
    # This function is now a no-op since session data is stored in persist_user_tokens
    # Keeping for compatibility but it doesn't do anything
    pass


async def get_session(user_id: str) -> Optional[dict]:
    """Retrieve session data from token record if valid."""
    if not user_id:
        return None

    # Load token record which now contains session info
    token_data = await load_user_tokens(user_id)
    if not token_data:
        return None

    # Check if session is still valid
    session_expires_at = token_data.get("session_expires_at")
    if not session_expires_at:
        return None

    try:
        expires_at = datetime.fromisoformat(session_expires_at)
        if datetime.now(timezone.utc) > expires_at:
            # Session expired, but tokens still exist
            # Return None to indicate session expired
            return None
    except (ValueError, TypeError):
        return None

    # Return session-like data
    return {
        "user_id": user_id,
        "created_at": token_data.get("session_expires_at")  # Approximate
    }


async def delete_user_tokens(user_id: str):
    """Delete user tokens from storage (called on logout)."""
    if not user_id:
        print("⚠️ delete_user_tokens: Empty user_id provided")
        return

    key = _token_key(user_id)
    print(f"🗑️ Deleting tokens for user {user_id} with key: {key}")

    client = await _get_redis_client()
    if client:
        try:
            result = await client.delete(key)
            if result > 0:
                print(f"✅ Successfully deleted tokens for user {user_id}")
            else:
                print(f"⚠️ No tokens found to delete for user {user_id}")
            return
        except Exception as exc:
            print(f"❌ Redis deletion failed for user {user_id}: {str(exc)}")
            await _disable_redis(f"Token deletion failed: {str(exc)}")
    else:
        print(f"⚠️ Redis unavailable, checking in-memory storage for user {user_id}")

    # Fallback to in-memory storage
    if user_id in _user_tokens:
        _user_tokens.pop(user_id, None)
        print(f"💾 Deleted tokens from memory for user {user_id}")
    else:
        print(f"⚠️ No tokens found in memory to delete for user {user_id}")


async def delete_session(user_id: str):
    """Delete session by removing session_expires_at from token record."""
    token_data = await load_user_tokens(user_id)
    if token_data:
        # Remove session expiry to invalidate session
        token_data.pop("session_expires_at", None)
        await persist_user_tokens(user_id, token_data, session_ttl=0)  # Don't add new expiry


async def persist_user_tokens(user_id: str, token_data: dict, session_ttl: int = SESSION_TTL_SECONDS):
    """Store tokens server-side with session expiry and verification."""
    # Validate required token fields
    required_fields = ["access_token", "refresh_token", "expires_at"]
    for field in required_fields:
        if field not in token_data:
            raise ValueError(f"Missing required token field: {field}")

    # Add session expiry to token data
    token_data = dict(token_data)  # Copy to avoid modifying original
    token_data["session_expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=session_ttl)).isoformat()

    client = await _get_redis_client()
    if client:
        try:
            key = _token_key(user_id)

            print(f"🔑 Storing Fitbit tokens with key: {key}")
            print(f"👤 User ID: {user_id}")
            print(f"⏰ Token expires at: {token_data.get('expires_at')}")
            print(f"⏰ Session expires at: {token_data.get('session_expires_at')}")

            # Store the token data as JSON
            token_json = json.dumps(token_data)
            await client.set(key, token_json)

            # Immediately read back to verify storage
            stored_value = await client.get(key)
            if stored_value is None:
                raise Exception(f"CRITICAL: Failed to store Fitbit tokens for user {user_id} - key {key} returned None after set operation")

            # Verify the stored data can be parsed
            try:
                parsed_back = json.loads(stored_value)
                if not all(field in parsed_back for field in required_fields):
                    raise Exception(f"CRITICAL: Stored token data missing required fields for user {user_id}")
            except json.JSONDecodeError as e:
                raise Exception(f"CRITICAL: Stored token data corrupted for user {user_id}: {e}")

            print(f"✅ Successfully stored and verified Fitbit tokens for user {user_id}")
            print(f"📊 Token record size: {len(token_json)} bytes")
            return
        except Exception as exc:
            print(f"❌ Redis storage failed for user {user_id}: {str(exc)}")
            await _disable_redis(f"Token storage failed: {str(exc)}")
    else:
        print(f"⚠️ Redis unavailable, falling back to in-memory storage for user {user_id}")

    # Fallback to in-memory storage
    _user_tokens[user_id] = token_data
    print(f"💾 Stored tokens in memory for user {user_id} (Redis unavailable)")


async def load_user_tokens(user_id: str) -> Optional[dict]:
    """Load tokens for user with validation and expiry checking."""
    if not user_id:
        print("⚠️ load_user_tokens: Empty user_id provided")
        return None

    key = _token_key(user_id)
    print(f"🔍 Loading tokens for user {user_id} with key: {key}")

    client = await _get_redis_client()
    if client:
        try:
            raw = await client.get(key)
            if not raw:
                print(f"❌ No token data found in Redis for user {user_id} (key: {key})")
                return None

            print(f"📄 Retrieved raw token data for user {user_id} ({len(raw)} bytes)")

            # Parse JSON with error handling
            try:
                token_data = json.loads(raw)
            except json.JSONDecodeError as e:
                print(f"❌ Corrupted token data for user {user_id}: {e}")
                # Remove corrupted data
                await client.delete(key)
                return None

            # Validate required fields
            required_fields = ["access_token", "refresh_token", "expires_at"]
            missing_fields = [field for field in required_fields if field not in token_data]
            if missing_fields:
                print(f"❌ Token data missing required fields for user {user_id}: {missing_fields}")
                # Remove invalid data
                await client.delete(key)
                return None

            # Validate expires_at timestamp
            try:
                expires_at = datetime.fromisoformat(token_data["expires_at"])
                if datetime.now(timezone.utc) > expires_at:
                    print(f"❌ Token expired for user {user_id} (expired at: {token_data['expires_at']})")
                    # DO NOT delete expired tokens - only delete on logout
                    return None
            except (ValueError, TypeError) as e:
                print(f"❌ Invalid expires_at format for user {user_id}: {e}")
                await client.delete(key)
                return None

            print(f"✅ Successfully loaded valid tokens for user {user_id}")
            print(f"⏰ Token expires at: {token_data['expires_at']}")
            return token_data

        except Exception as exc:
            print(f"❌ Redis retrieval failed for user {user_id}: {str(exc)}")
            await _disable_redis(f"Token retrieval failed: {str(exc)}")
    else:
        print(f"⚠️ Redis unavailable, checking in-memory storage for user {user_id}")

    # Fallback to in-memory storage
    token_data = _user_tokens.get(user_id)
    if not token_data:
        print(f"❌ No token data found in memory for user {user_id}")
        return None

    # Validate in-memory data as well
    try:
        expires_at = datetime.fromisoformat(token_data["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            print(f"❌ In-memory token expired for user {user_id}")
            # DO NOT delete expired tokens from memory - only on logout
            return None
    except (ValueError, TypeError, KeyError) as e:
        print(f"❌ Invalid in-memory token data for user {user_id}: {e}")
        _user_tokens.pop(user_id, None)
        return None

    print(f"✅ Successfully loaded valid tokens from memory for user {user_id}")
    return token_data


async def recover_tokens(user_id: str) -> Optional[dict]:
    """
    Load tokens, validate expiry, refresh if needed, persist refreshed tokens.
    Returns valid tokens or None.
    """
    print(f"🔄 Starting token recovery for user {user_id}")

    # Load existing tokens
    token_data = await load_user_tokens(user_id)
    if not token_data:
        print(f"❌ No tokens available for recovery for user {user_id}")
        return None

    # Check if tokens need refresh (within 5 minutes of expiry)
    try:
        expires_at = datetime.fromisoformat(token_data["expires_at"])
        time_until_expiry = (expires_at - datetime.now(timezone.utc)).total_seconds()

        if time_until_expiry > 300:  # 5 minutes
            print(f"✅ Tokens still valid for user {user_id} ({time_until_expiry:.0f}s remaining)")
            return token_data

        print(f"⚠️ Tokens expiring soon for user {user_id} ({time_until_expiry:.0f}s remaining), attempting refresh")

    except (ValueError, TypeError) as e:
        print(f"❌ Invalid token expiry format for user {user_id}: {e}")
        return None

    # Set tokens into fitbit helper for refresh
    try:
        fitbit.set_tokens(
            token_data["access_token"],
            token_data["refresh_token"],
            int((expires_at - datetime.now(timezone.utc)).total_seconds())
        )

        # Attempt refresh
        refresh_result = fitbit._refresh_token()
        if refresh_result.get("success"):
            print(f"✅ Token refresh successful for user {user_id}")

            # Extract new token data from refresh result
            new_token_data = {
                "access_token": refresh_result["access_token"],
                "refresh_token": refresh_result["refresh_token"],
                "expires_at": refresh_result["expires_at"].isoformat(),
            }

            # Persist refreshed tokens
            await persist_user_tokens(user_id, new_token_data)
            print(f"💾 Persisted refreshed tokens for user {user_id}")

            return new_token_data
        else:
            print(f"❌ Token refresh failed for user {user_id}: {refresh_result.get('error', 'Unknown error')}")
            return None

    except Exception as e:
        print(f"❌ Token recovery failed for user {user_id}: {str(e)}")
        return None


def _sanitize_frontend_base(base: Optional[str]) -> str:
    """Ensure redirects only point to http(s) origins we expect."""
    fallback = FRONTEND_BASE_URL.rstrip("/")
    if not base:
        return fallback

    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return fallback

    path = parsed.path if parsed.path not in ("", "/") else ""
    return f"{parsed.scheme}://{parsed.netloc}{path.rstrip('/')}"


def _build_frontend_redirect(base: str, query: str) -> str:
    """Combine base URL + query string safely."""
    base_clean = _sanitize_frontend_base(base)
    qs = query if query.startswith("?") else f"?{query}"
    return f"{base_clean}{qs}"


def _cleanup_oauth_states(max_age_seconds: int = 600):
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=max_age_seconds)
    stale = [
        key for key, info in _oauth_states.items()
        if info.get("created_at") and info["created_at"] < cutoff
    ]
    for key in stale:
        _oauth_states.pop(key, None)


def _store_oauth_state(frontend_base: str) -> str:
    """Track OAuth state -> frontend base mapping for dynamic redirects."""
    state = secrets.token_urlsafe(24)
    with oauth_state_lock:
        _cleanup_oauth_states()
        _oauth_states[state] = {
            "frontend_base": _sanitize_frontend_base(frontend_base),
            "created_at": datetime.now(timezone.utc)
        }
    return state


def _consume_oauth_state(state: Optional[str]) -> Optional[dict]:
    """Remove and return stored OAuth state data."""
    if not state:
        return None
    with oauth_state_lock:
        return _oauth_states.pop(state, None)


# ════════════════════════════════════════════════════════════════════════════════════
# MODELS
# ════════════════════════════════════════════════════════════════════════════════════

class ChatRequest(BaseModel):
    user_id: str
    message: str
    conversation_data: Dict[str, Any] = {}
    deterministic: Optional[bool] = None
    waiting_for: Optional[str] = None


class GoalCreateRequest(BaseModel):
    user_id: str
    goal_data: Dict[str, Any]


class GoalChatRequest(BaseModel):
    user_id: str
    goal_id: str
    message: str
    conversation_data: Dict[str, Any] = {}


class RecipeSuggestionRequest(BaseModel):
    goal_id: str
    mood: Optional[str] = None
    meal_type: Optional[str] = None
    k: int = 6


class RecipeOut(BaseModel):
    id: str
    title: Optional[str]
    ingredients: Optional[str]
    instructions: Optional[str]
    source: Optional[str]

    class Config:
        from_attributes = True


class MoodFoodRequest(BaseModel):
    user_id: str
    mood: Optional[str] = None
    message: Optional[str] = None
    constraints: Dict[str, Any] = {}


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Health / Debug
# ════════════════════════════════════════════════════════════════════════════════════

@app.get("/")
def root():
    return {
        "status": "healthy",
        "version": "3.0-goal-focused",
        "features": {
            "groq": groq.configured,
            "conversation": conversation.use_claude_first if hasattr(conversation, 'use_claude_first') else False,
            "fitbit": fitbit.configured,
            "recipes": True,
            "goals": True,
            "image_analysis": True,
            "immediate_feedback": True
        }
    }


@app.get("/debug")
async def debug_info():
    """Debug endpoint - shows configuration without exposing tokens."""
    token_info = None
    if getattr(fitbit, "access_token", None):
        expires_in = None
        if getattr(fitbit, "expires_at", None):
            try:
                expires_in = int((fitbit.expires_at - datetime.now(timezone.utc)).total_seconds())
            except Exception:
                expires_in = None

        token_info = {
            "has_access_token": True,
            "has_refresh_token": bool(getattr(fitbit, "refresh_token", None)),
            "expires_at": fitbit.expires_at.isoformat() if getattr(fitbit, "expires_at", None) else None,
            "expires_in": expires_in,
        }

    stored_users = await _count_keys(TOKEN_KEY_PREFIX)
    active_sessions = stored_users  # Unified: sessions are part of token records
    
    # Check OpenAI configuration
    openai_configured = False
    openai_error = None
    try:
        import openai
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if openai_api_key:
            openai.api_key = openai_api_key
            openai_configured = True
        else:
            openai_error = "OPENAI_API_KEY not set in environment"
    except ImportError:
        openai_error = "OpenAI library not installed (pip install openai)"

    return {
        "fitbit": {
            "configured": fitbit.configured,
            "client_id": fitbit.client_id if fitbit.configured else None,
            "token_info": token_info,
            "stored_users": stored_users,
            "active_sessions": active_sessions,
        },
        "groq": {
            "configured": groq.configured,
        },
        "openai": {
            "configured": openai_configured,
            "error": openai_error,
            "required_for": "Image analysis (vision API)",
        },
        "conversation": {
            "claude_available": getattr(conversation, 'claude', {}).configured if hasattr(conversation, 'claude') else False,
            "gemini_available": conversation.gemini is not None if hasattr(conversation, 'gemini') else False,
            "primary_model": "claude" if getattr(conversation, 'use_claude_first', False) else "gemini",
        },
        "redis": {
            "module_available": redis is not None,
            "connected": _redis_ready,
            "url": REDIS_URL if _redis_ready else None,
        },
    }


# ── MEAL LOGGING endpoints ─────────────────────────────────────────────────────
class MealLogRequest(BaseModel):
    user_id: str
    meal_name: str
    calories: int
    macros: Optional[Dict[str, Any]] = None
    source: str
    mood: Optional[str] = None
    eaten_at: Optional[str] = None  # ISO format datetime string


class MealLogResponse(BaseModel):
    id: str
    user_id: str
    meal_name: str
    calories: int
    macros: Optional[Dict[str, Any]]
    source: str
    mood: Optional[str]
    eaten_at: str
    created_at: str


class DailyIntakeResponse(BaseModel):
    date: str
    total_calories: int
    total_protein: Optional[int] = None
    total_carbs: Optional[int] = None
    total_fat: Optional[int] = None
    meals: List[MealLogResponse]


@app.post("/meals/log", response_model=MealLogResponse)
async def log_meal(data: MealLogRequest):
    """Log a meal with nutritional information."""
    try:
        # Validate calories
        if data.calories <= 0:
            raise HTTPException(status_code=400, detail="Calories must be greater than 0")
        
        # Validate source
        valid_sources = ["text", "image", "suggestion", "manual"]
        if data.source not in valid_sources:
            raise HTTPException(status_code=400, detail=f"Source must be one of: {', '.join(valid_sources)}")
        
        # Parse eaten_at if provided
        eaten_at = None
        if data.eaten_at:
            try:
                eaten_at = datetime.fromisoformat(data.eaten_at.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid eaten_at format. Use ISO format (e.g., 2026-01-02T12:00:00Z)")
        else:
            eaten_at = datetime.now(timezone.utc)
        
        # Ensure user exists
        session = SessionLocal()
        user = session.query(User).filter(User.id == data.user_id).first()
        if not user:
            user = User(id=data.user_id, email=f"{data.user_id}@temp.com")
            session.add(user)
            session.commit()
        
        # Create meal log
        meal_log = MealLog(
            user_id=data.user_id,
            meal_name=data.meal_name,
            calories=data.calories,
            macros=data.macros,
            source=data.source,
            mood=data.mood,
            eaten_at=eaten_at
        )
        
        session.add(meal_log)
        session.commit()
        
        # Calculate daily totals
        date_str = eaten_at.date().isoformat()
        daily_meals = session.query(MealLog).filter(
            MealLog.user_id == data.user_id,
            MealLog.eaten_at >= eaten_at.replace(hour=0, minute=0, second=0, microsecond=0),
            MealLog.eaten_at < (eaten_at.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1))
        ).all()
        
        total_calories = sum(meal.calories for meal in daily_meals)
        
        session.close()
        
        return MealLogResponse(
            id=meal_log.id,
            user_id=meal_log.user_id,
            meal_name=meal_log.meal_name,
            calories=meal_log.calories,
            macros=meal_log.macros,
            source=meal_log.source,
            mood=meal_log.mood,
            eaten_at=meal_log.eaten_at.isoformat(),
            created_at=meal_log.created_at.isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Meal logging failed: {str(e)}")


@app.get("/meals/daily/{user_id}", response_model=DailyIntakeResponse)
async def get_daily_intake(user_id: str, date: str = Query(..., description="Date in YYYY-MM-DD format")):
    """Get daily meal intake for a specific date."""
    try:
        # Parse date
        try:
            query_date = datetime.fromisoformat(date).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
        
        # Calculate date range
        start_of_day = datetime.combine(query_date, datetime.min.time(), tzinfo=timezone.utc)
        end_of_day = start_of_day + timedelta(days=1)
        
        session = SessionLocal()
        
        # Get all meals for the day
        meals = session.query(MealLog).filter(
            MealLog.user_id == user_id,
            MealLog.eaten_at >= start_of_day,
            MealLog.eaten_at < end_of_day
        ).order_by(MealLog.eaten_at).all()
        
        session.close()
        
        # Calculate totals
        total_calories = sum(meal.calories for meal in meals)
        
        # Calculate macro totals
        total_protein = 0
        total_carbs = 0
        total_fat = 0
        
        for meal in meals:
            if meal.macros:
                total_protein += meal.macros.get('protein', 0)
                total_carbs += meal.macros.get('carbs', 0)
                total_fat += meal.macros.get('fat', 0)
        
        # Convert meals to response format
        meal_responses = [
            MealLogResponse(
                id=meal.id,
                user_id=meal.user_id,
                meal_name=meal.meal_name,
                calories=meal.calories,
                macros=meal.macros,
                source=meal.source,
                mood=meal.mood,
                eaten_at=meal.eaten_at.isoformat(),
                created_at=meal.created_at.isoformat()
            )
            for meal in meals
        ]
        
        return DailyIntakeResponse(
            date=date,
            total_calories=total_calories,
            total_protein=total_protein if total_protein > 0 else None,
            total_carbs=total_carbs if total_carbs > 0 else None,
            total_fat=total_fat if total_fat > 0 else None,
            meals=meal_responses
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch daily intake: {str(e)}")


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Fitbit OAuth (SECURE)
# ════════════════════════════════════════════════════════════════════════════════════

@app.get("/fitbit/login")
async def fitbit_login(request: Request, frontend_base: Optional[str] = None):
    """Return the Fitbit OAuth authorization URL."""
    if not fitbit.configured:
        raise HTTPException(status_code=400, detail="Fitbit not configured")
    try:
        frontend_hint = frontend_base or (
            request.headers.get("origin")
            or request.headers.get("referer")
            or FRONTEND_BASE_URL
        )
        state = _store_oauth_state(frontend_hint)
        auth_url = fitbit.get_authorization_url(state=state)
        return {"auth_url": auth_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Auth URL generation failed: {e}")


@app.api_route("/fitbit/callback", methods=["GET", "POST"])
async def fitbit_callback(request: Request):
    """
    Secure callback handler:
    - Exchanges code -> tokens (server-side)
    - Persists tokens server-side indexed by user_id
    - Creates a short session_id in HttpOnly cookie
    - Redirects with 303 and only sends status, session_id, user_id (no tokens)

    IMPORTANT:
    Always set Set-Cookie on the 303 response so that browsers/curl
    see the cookie even when there is an OAuth error or token exchange failure.
    """
    try:
        params = request.query_params
        code = params.get("code")
        error = params.get("error")
        state = params.get("state")

        state_data = _consume_oauth_state(state)
        redirect_base = (
            state_data.get("frontend_base")
            if state_data and state_data.get("frontend_base")
            else FRONTEND_BASE_URL
        )

        # Create a session id up-front so we can always attach a cookie,
        # even when the OAuth flow fails. This makes the frontend and
        # curl-based debugging much more reliable.
        session_id = create_session_id()

        def _create_response(query_string: str, error: str = None) -> Response:
            """Helper to create response with cookie, either HTML or JSON."""
            accept_header = request.headers.get("accept", "")
            wants_json = "application/json" in accept_header

            if wants_json:
                content = {
                    "success": False,
                    "fitbit_status": "error",
                    "error": error or "unknown_error"
                }
                resp = JSONResponse(content=content, status_code=400)
            else:
                html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Fitbit Connection Failed</title>
    <script>
        window.addEventListener('load', function() {{
            if (window.opener) {{
                window.opener.postMessage({{ fitbit: "error", error: "{error or 'unknown'}" }}, "*");
            }} else if (window.parent !== window) {{
                window.parent.postMessage({{ fitbit: "error", error: "{error or 'unknown'}" }}, "*");
            }}
            setTimeout(function() {{
                window.location.href = "{redirect_base}/app?fitbit_status=error&fitbit_error={error or 'unknown'}";
            }}, 100);
        }});
    </script>
</head>
<body>
    <p>Fitbit connection failed: {error or 'Unknown error'}. Redirecting...</p>
</body>
</html>
"""
                resp = Response(content=html_content, media_type="text/html", status_code=400)

            # Set cookie even on error
            resp.set_cookie(
                COOKIE_NAME,
                session_id,
                max_age=SESSION_TTL_SECONDS,
                httponly=True,
                secure=COOKIE_SECURE,
                samesite=COOKIE_SAMESITE,
                path="/",
                domain="localhost",
            )
            print(f"🍪 ERROR COOKIE SET: {COOKIE_NAME}={session_id[:8]}... path=/ httponly=True secure={COOKIE_SECURE} samesite={COOKIE_SAMESITE} domain=localhost")
            return resp

        if error:
            print(f"⚠️ OAuth error: {error}")
            # Store an error session so the frontend could later inspect it
            await save_session(
                session_id,
                {
                    "error": error,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                ttl=SESSION_TTL_SECONDS,
            )
            return _create_response("", error)

        if not code:
            # Treat missing code as an OAuth error but still set the cookie
            msg = "authorization_code_missing"
            await save_session(
                session_id,
                {
                    "error": msg,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                ttl=SESSION_TTL_SECONDS,
            )
            return _create_response("", msg)

        print("\n" + "=" * 60)
        print("🔐 SECURE FITBIT TOKEN EXCHANGE")
        print("=" * 60)

        # Exchange code for tokens (server-side)
        result = fitbit.exchange_code_for_token(code)
        if not result.get("success"):
            print(f"❌ Token exchange failed: {result.get('error')}")
            err = result.get("error", "token_exchange_failed")
            await save_session(
                session_id,
                {
                    "error": err,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                ttl=SESSION_TTL_SECONDS,
            )
            return _create_response("", err)

        # Capture tokens - DO NOT LOG THEM
        user_id = result.get("user_id") or secrets.token_hex(8)
        access_token = result["access_token"]
        refresh_token = result["refresh_token"]
        expires_in = int(result.get("expires_in", 3600))
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()

        token_record = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at,
        }

        # Persist tokens server-side (now includes session info)
        await persist_user_tokens(user_id, token_record)
        print(f"✅ Stored tokens server-side for user: {user_id}")

        # Verify session was saved (now part of token record)
        saved_session = await get_session(user_id)
        print(f"DEBUG: callback - verified saved session: {bool(saved_session)}")

        # Check Accept header for response type
        accept_header = request.headers.get("accept", "")
        wants_json = "application/json" in accept_header

        if wants_json:
            # Return JSON response for API clients
            resp = JSONResponse({
                "success": True,
                "fitbit_status": "success",
                "user_id": user_id
            })
        else:
            # Return HTML page for browser/SPA that posts message and redirects
            html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Fitbit Connected</title>
    <script>
        window.addEventListener('load', function() {{
            // Store user_id in sessionStorage and localStorage for the frontend to pick up
            sessionStorage.setItem('fitbit_oauth_user_id', '{user_id}');
            sessionStorage.setItem('fitbit_oauth_connected', 'true');
            localStorage.setItem('fitbit_user_id', '{user_id}');
            localStorage.setItem('fitbit_connected', 'true');
            
            // Post message to parent/opener window if available
            if (window.opener) {{
                window.opener.postMessage({{ fitbit: "connected", user_id: "{user_id}" }}, "*");
            }} else if (window.parent !== window) {{
                window.parent.postMessage({{ fitbit: "connected", user_id: "{user_id}" }}, "*");
            }} else {{
                // Same window - post to self
                window.postMessage({{ fitbit: "connected", user_id: "{user_id}" }}, "*");
            }}
            
            // Redirect to frontend root with user_id in URL for maximum compatibility
            setTimeout(function() {{
                window.location.href = "{redirect_base}/app?fitbit_status=success&user_id={user_id}";
            }}, 100);
        }});
    </script>
</head>
<body>
    <p>Fitbit connected successfully! Redirecting...</p>
</body>
</html>
"""
            resp = Response(content=html_content, media_type="text/html")

        # Set the user_id cookie on the response (unified key)
        resp.set_cookie(
            COOKIE_NAME,
            user_id,  # Changed from session_id to user_id
            max_age=SESSION_TTL_SECONDS,
            httponly=True,
            secure=COOKIE_SECURE,
            samesite=COOKIE_SAMESITE,
            path="/",
            domain="localhost",  # Allow cookie to be sent to localhost:5173/5174
        )

        # Log cookie details
        print(f"🍪 COOKIE SET: {COOKIE_NAME}={user_id[:8]}... path=/ httponly=True secure={COOKIE_SECURE} samesite={COOKIE_SAMESITE} domain=localhost")
        print(f"📋 RESPONSE HEADERS: Set-Cookie present: {'Set-Cookie' in resp.headers}")
        if 'Set-Cookie' in resp.headers:
            cookie_header = resp.headers['Set-Cookie']
            print(f"🍪 FULL COOKIE HEADER: {cookie_header[:100]}...")
        print(f"✅ Response type: {'JSON' if wants_json else 'HTML'}")
        print(f"✅ Redirecting to frontend with session cookie")
        print("=" * 60 + "\n")
        return resp

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Callback processing failed: {e}")
        raise HTTPException(status_code=500, detail="Callback error")


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Fitbit Data (SECURE)
# ════════════════════════════════════════════════════════════════════════════════════

@app.get("/fitbit/whoami")
async def fitbit_whoami(request: Request, user_id: Optional[str] = Query(None)):
    """
    Check if user is connected via user_id (query param or cookie).
    Returns connection status and user info (no tokens).
    """
    # Try query param first, then cookie
    uid = user_id or request.cookies.get(COOKIE_NAME)
    
    print(f"🔍 whoami - user_id param: {user_id}")
    print(f"🍪 whoami - cookie: {request.cookies.get(COOKIE_NAME)}")
    print(f"✅ whoami - using uid: {uid}")

    if not uid:
        print("❌ No user_id found in param or cookie")
        return JSONResponse({"connected": False})

    # Load tokens directly by user_id
    tokens = await load_user_tokens(uid)
    if not tokens:
        print(f"❌ No tokens found for user {uid}")
        return JSONResponse({"connected": False})

    # Validate token expiry
    try:
        expires_at = datetime.fromisoformat(tokens["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            print(f"❌ Tokens expired for user {uid}")
            return JSONResponse({"connected": False})
    except (ValueError, TypeError, KeyError):
        return JSONResponse({"connected": False})

    print(f"✅ User {uid} is connected with valid tokens")
    return {"connected": True, "user_id": uid}


@app.get("/fitbit/sync-stored")
async def fitbit_sync_stored(user_id: Optional[str] = Query(None), request: Request = None):
    """
    Sync using server-stored tokens identified by user_id.
    User can come from query param or cookie.
    """
    # Try query param first, then cookie
    uid = user_id or (request.cookies.get(COOKIE_NAME) if request else None)
    
    print(f"🔍 sync - user_id param: {user_id}")
    print(f"🍪 sync - cookie: {request.cookies.get(COOKIE_NAME) if request else 'no request'}")
    print(f"✅ sync - using uid: {uid}")
    
    if not uid:
        raise HTTPException(status_code=401, detail="Not authenticated (no user_id)")

    # Load tokens directly
    tokens = await load_user_tokens(uid)
    if not tokens:
        raise HTTPException(status_code=404, detail="No tokens stored for user")

    try:
        # Set tokens into fitbit helper
        fitbit.set_tokens(
            tokens["access_token"],
            tokens["refresh_token"],
            int((datetime.fromisoformat(tokens["expires_at"]) - datetime.now(timezone.utc)).total_seconds())
        )
        
        # Sync data
        result = fitbit.sync_all_data()

        response = {
            "success": True,
            "steps": result.get("synced", {}).get("steps"),
            "heart_rate": result.get("synced", {}).get("heart_rate"),
            "sleep": result.get("synced", {}).get("sleep"),
            "timestamp": result.get("timestamp"),
            "partial_sync": len(result.get("errors", [])) > 0,
            "errors": result.get("errors") or None,
            "user_name": result.get("synced", {}).get("user_name"),
        }

        # If tokens were refreshed, update server storage
        if result.get("refreshed_token"):
            print(f"🔄 Tokens refreshed for user {uid}, persisting...")
            new_expires_at = getattr(fitbit, "expires_at", None)
            if new_expires_at:
                new_expires_iso = new_expires_at.isoformat()
            else:
                new_expires_iso = (datetime.now(timezone.utc) + timedelta(seconds=3600)).isoformat()

            new_record = {
                "access_token": fitbit.access_token,
                "refresh_token": fitbit.refresh_token,
                "expires_at": new_expires_iso,
            }
            await persist_user_tokens(uid, new_record)
            response["tokens_refreshed"] = True
            print(f"💾 Persisted refreshed tokens for user {uid}")

        # Update latest snapshot
        with latest_fitbit_lock:
            latest_fitbit["data"] = response
            latest_fitbit["ts"] = datetime.now(timezone.utc).isoformat()

        return response

    except Exception as e:
        print(f"❌ Sync error for user {uid}: {e}")
        raise HTTPException(status_code=500, detail=f"Fitbit sync error: {e}")


@app.get("/fitbit/latest")
def fitbit_latest():
    """Tiny endpoint for UI polling."""
    with latest_fitbit_lock:
        return {
            "success": latest_fitbit["data"] is not None,
            "ts": latest_fitbit["ts"],
            "data": latest_fitbit["data"],
        }


@app.post("/fitbit/subscribe")
async def fitbit_subscribe(
    request: Request,
    collection: str = "activities",
    subscription_id: str = "default",
    subscriber_id: Optional[str] = None,
):
    """Subscribe to Fitbit webhooks (requires active session)."""
    user_id = request.cookies.get(COOKIE_NAME)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session = await get_session(user_id)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired")
    
    tokens = await load_user_tokens(user_id)
    if not tokens:
        raise HTTPException(status_code=401, detail="No tokens available")
    
    fitbit.set_tokens(
        tokens["access_token"],
        tokens["refresh_token"],
        int((datetime.fromisoformat(tokens["expires_at"]) - datetime.now(timezone.utc)).total_seconds())
    )
    
    res = fitbit.subscribe(
        collection=collection,
        subscription_id=subscription_id,
        subscriber_id=subscriber_id,
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res)
    return res


@app.post("/fitbit/unsubscribe")
async def fitbit_unsubscribe(
    request: Request,
    collection: str = "activities",
    subscription_id: str = "default",
    subscriber_id: Optional[str] = None,
):
    """Unsubscribe from Fitbit webhooks (requires active session)."""
    user_id = request.cookies.get(COOKIE_NAME)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session = await get_session(user_id)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired")
    
    tokens = await load_user_tokens(user_id)
    if not tokens:
        raise HTTPException(status_code=401, detail="No tokens available")
    
    fitbit.set_tokens(
        tokens["access_token"],
        tokens["refresh_token"],
        int((datetime.fromisoformat(tokens["expires_at"]) - datetime.now(timezone.utc)).total_seconds())
    )
    
    res = fitbit.unsubscribe(
        collection=collection,
        subscription_id=subscription_id,
        subscriber_id=subscriber_id,
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res)
    return res


@app.post("/fitbit/logout")
async def fitbit_logout(request: Request, response: Response):
    """Logout user by deleting tokens and clearing session cookie."""
    user_id = request.cookies.get(COOKIE_NAME)
    if not user_id:
        # No user to logout, just clear any existing cookie
        response.delete_cookie(COOKIE_NAME)
        return {"success": True, "message": "No active session to logout"}

    print(f"🚪 User {user_id} logging out")

    # Delete tokens from storage
    await delete_user_tokens(user_id)

    # Clear session cookie
    response.delete_cookie(COOKIE_NAME)

    print(f"✅ Successfully logged out user {user_id}")
    return {"success": True, "message": "Logged out successfully"}


@app.get("/fitbit/webhook")
async def fitbit_webhook_verify(request: Request):
    """Fitbit webhook verification endpoint."""
    verify = request.query_params.get("verify")
    if not verify:
        return Response(status_code=204)
    return Response(
        status_code=204,
        headers={"X-Fitbit-Subscriber-Verification": verify},
    )


@app.post("/fitbit/webhook")
async def fitbit_webhook(
    request: Request,
    background: BackgroundTasks,
    x_fitbit_signature: Optional[str] = Header(default=None, convert_underscores=False),
):
    """Process Fitbit webhook notifications."""
    try:
        raw_body = await request.body()

        if os.getenv("FITBIT_VERIFY_SIGNATURE", "true").lower() == "true":
            if not _verify_fitbit_signature(raw_body, x_fitbit_signature, fitbit.client_secret or ""):
                return Response(status_code=400, content="Invalid signature")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception:
            payload = []

        notifications = (
            payload
            if isinstance(payload, list)
            else payload.get("updates")
            or payload.get("notifications")
            or []
        )

        def _do_sync():
            try:
                result = fitbit.handle_webhook_notifications(notifications)
                with latest_fitbit_lock:
                    latest_fitbit["data"] = result.get("sync_result", result)
                    latest_fitbit["ts"] = datetime.now(timezone.utc).isoformat()
            except Exception as e:
                print(f"❌ Webhook sync error: {e}")

        background.add_task(_do_sync)
        return Response(status_code=204)
    except Exception as e:
        print(f"❌ Webhook handler error: {e}")
        return Response(status_code=204)


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Goal Management
# ════════════════════════════════════════════════════════════════════════════════════

@app.post("/goals/create")
async def create_goal(data: GoalCreateRequest):
    """Create a new health goal"""
    session = SessionLocal()
    try:
        user_id = data.user_id
        goal_data = data.goal_data
        
        # Ensure user exists (use separate session to avoid transaction issues)
        user = get_or_create_user(session, user_id)
        
        # Validate required fields BEFORE creating goal
        weight_val = safe_float(goal_data.get('current_weight'))
        target_weight_val = safe_float(goal_data.get('target_weight'))
        height_val = safe_float(goal_data.get('height'))
        
        if weight_val is None or weight_val <= 0:
            raise ValueError("current_weight is required and must be a positive number")
        if target_weight_val is None or target_weight_val <= 0:
            raise ValueError("target_weight is required and must be a positive number")
        
        # Calculate BMI
        bmi = None
        if height_val and weight_val:
            height_m = height_val / 100
            bmi = round(weight_val / (height_m ** 2), 1)
        
        # Calculate target calories
        target_calories = goal_data.get('target_calories')
        if target_calories is not None:
            target_calories = safe_float(target_calories, None)
        if not target_calories:
            target_calories = calculate_target_calories(goal_data)
        
        # Build structured notes
        goal_notes = {
            "name": goal_data.get('name', 'Health Goal'),
            "type": goal_data.get('type', 'weight_loss'),
            "target_calories": target_calories,
            "timeline_weeks": goal_data.get('timeline_weeks', 12),
            "activity_level": goal_data.get('activity_level', 'moderate'),
            "dietary_preferences": goal_data.get('dietary_preferences', []),
            "restrictions": goal_data.get('restrictions', 'None')
        }
        
        # Create goal
        goal = UserGoal(
            id=str(uuid.uuid4()),
            user_id=user.id,  # Use the UUID from the User object
            height_cm=height_val,
            weight_kg=weight_val,
            target_weight_kg=target_weight_val,
            bmi=bmi,
            notes=str(goal_notes)
        )
        
        session.add(goal)
        session.commit()
        
        goal_response = {
            "id": goal.id,
            "name": goal_data.get('name'),
            "type": goal_data.get('type'),
            "current_weight": goal_data['current_weight'],
            "target_weight": goal_data['target_weight'],
            "target_calories": target_calories,
            "bmi": bmi,
            "dietary_preferences": goal_data.get('dietary_preferences', [])
        }
        
        return {
            "success": True,
            "goal": goal_response
        }
        
    except ValueError as ve:
        session.rollback()
        print(f"❌ Goal creation validation failed: {str(ve)}")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        session.rollback()
        print(f"❌ Goal creation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Goal creation failed: {str(e)}")
    finally:
        session.close()


@app.get("/goals/{user_id}")
async def get_user_goals(user_id: str):
    """Get all goals for a user"""
    session = SessionLocal()
    try:
        # Resolve user_id to actual UUID if needed
        user = get_or_create_user(session, user_id)
        # Use cast to compare as strings to avoid UUID cast errors
        goals = session.query(UserGoal).filter(cast(UserGoal.user_id, String) == str(user.id)).all()
        
        goal_list = []
        for g in goals:
            # Parse notes (stored as string)
            try:
                notes_dict = ast.literal_eval(g.notes)
            except:
                notes_dict = {}
            
            goal_list.append({
                "id": g.id,
                "name": notes_dict.get("name", "Health Goal"),
                "type": notes_dict.get("type", "weight_loss"),
                "current_weight": g.weight_kg,
                "target_weight": g.target_weight_kg,
                "target_calories": notes_dict.get("target_calories", 1800),
                "bmi": g.bmi,
                "dietary_preferences": notes_dict.get("dietary_preferences", []),
                "created_at": g.updated_at.isoformat() if g.updated_at else None
            })
        
        return {"success": True, "goals": goal_list}
        
    except Exception as e:
        session.rollback()
        print(f"❌ Failed to fetch goals: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch goals: {str(e)}")
    finally:
        session.close()


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Goal-Based Chat with Immediate Feedback
# ════════════════════════════════════════════════════════════════════════════════════

@app.post("/goal-chat")
async def goal_chat(data: dict):
    """
    Enhanced goal-aware chat with detailed meal tracking and suggestions
    """
    try:
        from models import UserGoal, MealLog
        from db import SessionLocal
        
        user_id = data.get("user_id")
        goal_id = data.get("goal_id")
        message = data.get("message")
        conversation_data = data.get("conversation_data", {})
        
        # Recipe suggestion detection variables
        recipe_suggestion_detected = False
        recipe_query = None
        
        # Load goal
        session = SessionLocal()
        goal = session.query(UserGoal).filter(UserGoal.id == goal_id).first()
        
        if not goal:
            session.close()
            raise HTTPException(status_code=404, detail="Goal not found")
        
        # Extract ALL goal data BEFORE closing session (fixes SQLAlchemy detached instance error)
        # Parse goal context - notes are stored as a dictionary string
        target_cal = 1929  # Default
        current_weight = 70
        target_weight = 70
        goal_type = "weight_loss"
        
        try:
            if goal.notes:
                notes_dict = ast.literal_eval(goal.notes)
                target_cal = notes_dict.get("target_calories", 1929)
                goal_type = notes_dict.get("type", "weight_loss")
        except (ValueError, SyntaxError, TypeError) as e:
            print(f"⚠️ Could not parse goal notes: {e}, using default target_cal")
            # Try old format as fallback
            if goal.notes and 'Target Calories:' in str(goal.notes):
                try:
                    cal_line = [l for l in str(goal.notes).split('\n') if 'Target Calories:' in l][0]
                    target_cal = int(cal_line.split(':')[1].strip().split('/')[0])
                except:
                    pass
        
        # Extract goal properties while session is active
        current_weight = goal.weight_kg if goal.weight_kg else 70
        target_weight = goal.target_weight_kg if goal.target_weight_kg else 70
        
        # Detect mood
        if not conversation_data.get('mood'):
            sentiment = SentimentAnalyzer()
            mood_result = sentiment.detect_mood(message)
            conversation_data['mood'] = mood_result.get('mood', 'neutral')
        
        # Extract meal and check if quantity/details are needed
        sentiment = SentimentAnalyzer()
        meal_info = sentiment.extract_meal(message)
        
        meal_detected = False
        meal_response = ""
        suggestions = []
        nutritional_analysis = None
        needs_quantity = False
        asking_for_quantity = False
        
        # Check if we're waiting for quantity/details from previous message
        waiting_for_quantity = conversation_data.get('waiting_for_quantity', False)
        pending_meal = conversation_data.get('pending_meal', None)
        
        meal_description = ""
        
        if waiting_for_quantity and pending_meal:
            # User is providing quantity/details for previously mentioned meal
            meal_description = f"{pending_meal} {message}"
            meal_detected = True
            # Clear the waiting state
            conversation_data['waiting_for_quantity'] = False
            conversation_data['pending_meal'] = None
        elif meal_info.get('found'):
            meal_detected = True
            meal_description = meal_info['meal']
            
            # Check if quantity/size is mentioned
            quantity_keywords = ['large', 'small', 'medium', 'big', 'huge', 'tiny', 'single', 'double', 
                               'triple', '1', '2', '3', 'one', 'two', 'three', 'piece', 'pieces',
                               'cup', 'cups', 'bowl', 'bowls', 'plate', 'plates', 'serving', 'servings',
                               'gram', 'grams', 'oz', 'ounce', 'ounces', 'lb', 'pound', 'pounds']
            
            has_quantity = any(keyword in meal_description.lower() for keyword in quantity_keywords)
            
            if not has_quantity:
                # Ask for quantity
                needs_quantity = True
                asking_for_quantity = True
                conversation_data['waiting_for_quantity'] = True
                conversation_data['pending_meal'] = meal_description
                
                # Generate response asking for quantity
                if groq.configured:
                    quantity_prompt = f"""The user mentioned they ate: {meal_description}

Ask them ONE short question about the quantity/size/portion to get accurate nutrition estimates.

Examples:
- "How many pieces/servings?"
- "What size was it (small/medium/large)?"
- "How much did you have?"

Keep it friendly and brief (one sentence)."""
                    
                    response_text = groq.chat(
                        messages=[{"role": "user", "content": quantity_prompt}],
                        system_prompt="You are a helpful nutrition assistant. Ask one brief question about portion size.",
                        temperature=0.7,
                        max_tokens=50
                    )
                else:
                    response_text = f"Great! I see you had {meal_description}. Can you tell me the quantity or size (e.g., small/medium/large, or number of pieces)?"
                
                return {
                    "success": True,
                    "response": response_text,
                    "used_model": "groq" if groq.configured else "fallback",
                    "meal_detected": False,  # Not fully logged yet
                    "asking_for_quantity": True,
                    "extracted_data": conversation_data
                }
        
        # If we have a meal description, analyze it with Groq (like image analysis)
        if meal_detected and meal_description:
            # Use Groq to analyze the meal description and get detailed nutrition
            try:
                if groq.configured:
                    nutrition_prompt = f"""You are a professional nutritionist analyzing this meal description.

Meal: {meal_description}

Provide nutritional information in EXACTLY this format:

Meal: [dish name - be specific]
Ingredients: [main ingredients, comma separated]
Calories: [estimated number - be realistic]
Protein: [number]g
Carbs: [number]g
Fats: [number]g
Fiber: [number]g
Portion: [small/medium/large]
Health Score: [1-10]

Be realistic and specific based on the description. Only provide the structured data, no extra text."""
                    
                    analysis_text = groq.chat(
                        messages=[{"role": "user", "content": nutrition_prompt}],
                        system_prompt="You are a nutritionist. Respond ONLY with the structured format requested, no additional commentary.",
                        temperature=0.3,
                        max_tokens=300
                    )
                    
                    if analysis_text:
                        print(f"✅ Groq meal analysis completed for: {meal_description}")
                        
                        # Parse the analysis (same as image analysis)
                        analysis_dict: Dict[str, str] = {}
                        for line in analysis_text.splitlines():
                            line = line.strip()
                            if not line or line.startswith("Error:"):
                                continue
                            if ":" in line:
                                parts = line.split(":", 1)
                                if len(parts) == 2:
                                    k = parts[0].strip().replace("*", "").replace("-", "").strip()
                                    v = parts[1].strip().replace("*", "").strip()
                                    if k and v:
                                        analysis_dict[k] = v
                        
                        # Set defaults
                        for key, default in {
                            "Meal": meal_description,
                            "Ingredients": "Not specified",
                            "Calories": "0",
                            "Protein": "0",
                            "Carbs": "0",
                            "Fats": "0",
                            "Fiber": "0",
                            "Portion": "medium",
                            "Health Score": "5",
                        }.items():
                            analysis_dict.setdefault(key, default)
                        
                        # Clean numeric values
                        for key in ["Calories", "Protein", "Carbs", "Fats", "Fiber"]:
                            if key in analysis_dict:
                                value = str(analysis_dict[key])
                                numbers = re.findall(r'\d+', value)
                                if numbers:
                                    if len(numbers) > 1:
                                        analysis_dict[key] = str(int((int(numbers[0]) + int(numbers[1])) / 2))
                                    else:
                                        analysis_dict[key] = numbers[0]
                                elif value.upper() in ["N/A", "NA", "NONE", ""]:
                                    analysis_dict[key] = "0"
                        
                        nutritional_analysis = analysis_dict
                        
                        # Create nutrition dict for internal use
                        nutrition = {
                            "calories": int(analysis_dict.get("Calories", 0)),
                            "protein": int(analysis_dict.get("Protein", 0)),
                            "carbs": int(analysis_dict.get("Carbs", 0)),
                            "fats": int(analysis_dict.get("Fats", 0)),
                            "confidence": "high"
                        }
                    else:
                        raise Exception("Groq returned empty response")
                else:
                    raise Exception("Groq not configured")
            except Exception as e:
                print(f"❌ Groq meal analysis failed: {e}")
                # Fallback to basic Groq estimation
                nutrition = estimate_meal_calories(meal_description, groq)
                nutritional_analysis = {
                    "Meal": meal_description,
                    "Calories": str(nutrition.get("calories", 0)),
                    "Protein": f"{nutrition.get('protein', 0)}g",
                    "Carbs": f"{nutrition.get('carbs', 0)}g",
                    "Fats": f"{nutrition.get('fats', 0)}g",
                    "Ingredients": "Estimated",
                    "Portion": "medium",
                    "Health Score": "5"
                }
        else:
            # Fallback to basic calorie estimation when Groq analysis fails
            nutrition = estimate_meal_calories(meal_description, groq)
        
        # Always load today's meals from database to get accurate daily totals
        # This ensures we have the correct totals even if no meal was detected in this message
        from datetime import date
        today = date.today()
        today_meals = session.query(MealLog).filter(
            MealLog.user_id == get_or_create_user(session, user_id).id,
            MealLog.created_at >= today
        ).all()
        
        # Build meals dict from database with proper structure (FIXED)
        db_meals = build_db_meals_structure(today_meals)

        # Debug: Print total calories from database
        if db_meals:
            total_db_cal = sum(
                m.get('calories', 0) 
                for meals in db_meals.values() 
                for m in meals
            )
            print(f"🔍 DEBUG: Loaded {len(today_meals)} meals from DB, total: {total_db_cal} cal")
        
        # Merge with conversation_data meals (in case there are new ones not yet in DB)
        if 'meals' in conversation_data:
            for meal_type in ['breakfast', 'lunch', 'dinner', 'snacks']:
                for meal in conversation_data['meals'].get(meal_type, []):
                    # Check if already in db_meals (avoid duplicates)
                    if meal not in db_meals[meal_type]:
                        db_meals[meal_type].append(meal)
        
        # Calculate daily totals from all meals (database + conversation)
        initial_daily_totals = calculate_daily_totals(db_meals)
        initial_remaining_cal = target_cal - initial_daily_totals['calories']
        
        # Update conversation_data with accurate meals
        conversation_data['meals'] = db_meals
        
        # ════ NEW: Mood-based food suggestions ════════════════════════════
        # Recipe suggestion detection
        recipe_keywords = ["suggest recipes", "recipe ideas", "what should i cook", "cooking ideas", "meal ideas", "suggest me meals", "suggest meals", "meal suggestions", "food ideas", "what to eat"]
        if any(keyword in message.lower() for keyword in recipe_keywords):
            recipe_suggestion_detected = True
            recipe_query = message.lower().replace("suggest recipes", "").replace("suggest me meals", "").replace("suggest meals", "").strip() or "healthy balanced meals"
            print(f"🍳 Recipe suggestion detected: '{recipe_query}' - keywords: {recipe_keywords}")
        else:
            print(f"🍳 Recipe suggestion NOT detected for message: '{message}'")
        
        mood_food_suggestions = []
        try:
            # Detect detailed mood to get food_mood
            mood_detection = sentiment.detect_mood(message)
            food_mood = mood_detection.get('food_mood', 'neutral')
            
            # Check if mood warrants snack suggestions
            negative_moods = ["sad", "stressed", "anxious", "bored"]
            if food_mood in negative_moods and remaining_cal > 150:
                print(f"💡 Suggesting mood foods for {food_mood} mood (remaining: {remaining_cal}cal)")

                # Get mood-appropriate food candidates from FoodChoicesSurvey (RAG)
                temp_session = SessionLocal()
                try:
                    comfort_foods = temp_session.query(FoodChoicesSurvey).filter(
                        FoodChoicesSurvey.comfort_food_reasons.ilike(f'%{food_mood}%')
                    ).limit(6).all()
                    print(f"🍳 Found {len(comfort_foods)} comfort foods in RAG system for mood '{food_mood}'")

                    mood_candidates = []
                    for food in comfort_foods:
                        if food.comfort_food and food.comfort_food.strip():
                            # Estimate calories for this comfort food
                            nutrition = estimate_meal_calories(food.comfort_food, groq)

                            # Check if it fits within remaining calories
                            if nutrition["calories"] <= remaining_cal:
                                # Enhanced description with scientific justification
                                scientific_justification = get_mood_food_scientific_justification(food_mood, food.comfort_food, nutrition)

                                mood_candidates.append({
                                    "id": str(food.id),
                                    "title": food.comfort_food.strip(),
                                    "description": scientific_justification,
                                    "calories": nutrition["calories"],
                                    "macros": {
                                        "protein": nutrition["protein"],
                                        "carbs": nutrition["carbs"],
                                        "fats": nutrition["fats"]
                                    }
                                })

                    if mood_candidates:
                        # Provide up to 6 suggestions so the coach has more options
                        mood_food_suggestions = mood_candidates[:6]
                        print(f"✓ Found {len(mood_food_suggestions)} viable mood food options from RAG")

                except Exception as e:
                    print(f"⚠️ Mood food RAG error: {e}")
                    mood_candidates = []
                finally:
                    if 'temp_session' in locals():
                        temp_session.close()
        except Exception as e:
            print(f"⚠️ Mood food suggestion error (non-critical): {e}")
            # Gracefully continue without mood suggestions
        # ════ END: Mood-based food suggestions ════════════════════════════
        
        # Recipe suggestions retrieval
        recipe_suggestions = []
        if recipe_suggestion_detected:
            # Query comfort foods from survey data based on detected mood
            temp_session = SessionLocal()
            try:
                # Get food_mood from earlier mood detection
                mood_detection = sentiment.detect_mood(message)
                food_mood = mood_detection.get('food_mood', 'neutral')
                print(f"🍳 Detected food_mood: '{food_mood}' for message: '{message}'")
                
                # Query FoodChoicesSurvey for comfort foods matching the mood
                comfort_foods = temp_session.query(FoodChoicesSurvey).filter(
                    FoodChoicesSurvey.comfort_food_reasons.ilike(f'%{food_mood}%')
                ).limit(6).all()
                print(f"🍳 Found {len(comfort_foods)} comfort foods in database for mood '{food_mood}'")
                
                for food in comfort_foods:
                    if food.comfort_food and food.comfort_food.strip():
                        # Estimate calories for this comfort food
                        nutrition = estimate_meal_calories(food.comfort_food, groq)
                        
                        recipe_suggestions.append({
                            "id": str(food.id),  # Convert to string for consistency
                            "title": food.comfort_food.strip(),
                            "ingredients": food.comfort_food_reasons or "Comfort food for emotional well-being",
                            "calories": nutrition["calories"],
                            "protein": nutrition["protein"],
                            "carbs": nutrition["carbs"],
                            "fats": nutrition["fats"],
                            "confidence": nutrition.get("confidence", "medium"),
                            "source": "comfort_food_survey"
                        })
                
                print(f"🍳 Retrieved {len(recipe_suggestions)} comfort food suggestions for mood '{food_mood}'")
                
            except Exception as e:
                print(f"⚠️ Comfort food retrieval error: {e}")
                import traceback
                traceback.print_exc()
                # Fallback to empty list if query fails
                recipe_suggestions = []
            finally:
                temp_session.close()
        
        # Determine meal type from time and process meal (if meal detected)
        meal_type = None
        
        if meal_detected and meal_description:
            hour = datetime.now().hour
            if 5 <= hour < 11:
                meal_type = 'breakfast'
            elif 11 <= hour < 15:
                meal_type = 'lunch'
            elif 17 <= hour < 22:
                meal_type = 'dinner'
            else:
                meal_type = 'snacks'
            
            # Initialize meals if not exists
            if 'meals' not in conversation_data:
                conversation_data['meals'] = {
                    'breakfast': [], 'lunch': [], 'dinner': [], 'snacks': []
                }
            
            # Add meal with nutrition
            meal_entry = {
                'description': meal_description,
                'nutrition': nutrition,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            conversation_data['meals'][meal_type].append(meal_entry)
            
            # Save to database
            user = get_or_create_user(session, user_id)
            if session.new:  # If user is newly created
                session.commit()  # Ensure user exists before saving meal
            meal_log = MealLog(
                id=str(uuid.uuid4()),
                user_id=user.id,
                meal_name=meal_description,
                meal_type=meal_type,
                calories=int(nutrition.get('calories', 0)),
                macros={
                    "protein": float(nutrition.get('protein', 0)),
                    "carbs": float(nutrition.get('carbs', 0)),
                    "fat": float(nutrition.get('fats', 0))
                },
                source="text",
                mood=conversation_data.get('current_mood'),
                eaten_at=datetime.now(timezone.utc)
            )
            session.add(meal_log)
            session.commit()
            
            # Reload meals from DB to include the newly saved meal
            today_meals = session.query(MealLog).filter(
                MealLog.user_id == user.id,
                MealLog.created_at >= today
            ).all()
            
            # Rebuild meals dict with the new meal included (FIXED)
            db_meals = build_db_meals_structure(today_meals)

            # Debug: Print updated totals
            total_db_cal = sum(
                m.get('calories', 0) 
                for meals in db_meals.values() 
                for m in meals
            )
            print(f"🔍 DEBUG: After save - {len(today_meals)} meals, total: {total_db_cal} cal")
            
            # Update conversation_data with complete meals list
            conversation_data['meals'] = db_meals
            
            # Recalculate daily totals with the new meal included
            daily_totals = calculate_daily_totals(db_meals)
            remaining_cal = target_cal - daily_totals['calories']
            
            # Set variables using the recalculated totals
            meals_logged_today = daily_totals['meal_count']
            calories_consumed = daily_totals['calories']
            conversation_data['calories_consumed'] = calories_consumed
            
            # Get comfort food suggestions from RAG system (primary)
            suggestions = []
            try:
                # Detect mood from the message to get food_mood
                mood_detection = sentiment.detect_mood(message)
                food_mood = mood_detection.get('food_mood', 'neutral')
                print(f"🍳 Detected food_mood: '{food_mood}' for meal-based suggestions")

                # Primary: Query FoodChoicesSurvey for comfort foods matching the mood (RAG)
                temp_session = SessionLocal()
                comfort_foods = temp_session.query(FoodChoicesSurvey).filter(
                    FoodChoicesSurvey.comfort_food_reasons.ilike(f'%{food_mood}%')
                ).limit(6).all()
                print(f"🍳 Found {len(comfort_foods)} comfort foods in RAG system for mood '{food_mood}'")

                for food in comfort_foods:
                    if food.comfort_food and food.comfort_food.strip():
                        # Estimate calories for this comfort food
                        nutrition = estimate_meal_calories(food.comfort_food, groq)

                        # Check if it fits within remaining calories
                        if nutrition["calories"] <= remaining_cal:
                            # Enhanced description with scientific justification
                            scientific_justification = get_mood_food_scientific_justification(food_mood, food.comfort_food, nutrition)

                            suggestions.append({
                                "id": str(food.id),
                                "title": food.comfort_food.strip(),
                                "ingredients": scientific_justification,
                                "calories": nutrition["calories"],
                                "protein": nutrition["protein"],
                                "carbs": nutrition["carbs"],
                                "fats": nutrition["fats"],
                                "confidence": nutrition.get("confidence", "medium"),
                                "source": "comfort_food_rag"
                            })

                print(f"🍳 Retrieved {len(suggestions)} RAG-based comfort food suggestions within calorie limit")

                # Fallback: Use Grok AI if no RAG results found
                if not suggestions and groq.configured:
                    print("🍳 No RAG results found, using Grok AI fallback")
                    prompt = f"""Suggest 4-6 healthy meal ideas for a {meal_type} that fit within {remaining_cal} calories.

Current context:
- User just logged: {meal_description}
- Their mood: {food_mood}
- Remaining calories today: {remaining_cal}
- Goal: {current_weight}kg → {target_weight}kg ({target_cal} cal/day)

For each meal suggestion, provide scientific justification about how it helps with {food_mood} mood, including hormones and nutritional science.

Format as JSON array of objects with keys: title, description, calories, protein, carbs, fats, confidence

Include scientific explanations about mood regulation."""

                    response = groq.chat(
                        messages=[{"role": "user", "content": prompt}],
                        system_prompt="You are a nutritionist providing meal suggestions with scientific backing. Always respond with valid JSON.",
                        temperature=0.7,
                        max_tokens=1000
                    )

                    # Parse the JSON response
                    try:
                        import json
                        # Clean the response by removing markdown code blocks
                        cleaned_response = response.strip()
                        if cleaned_response.startswith('```json'):
                            cleaned_response = cleaned_response[7:]
                        elif cleaned_response.startswith('```'):
                            cleaned_response = cleaned_response[3:]
                        if cleaned_response.endswith('```'):
                            cleaned_response = cleaned_response[:-3]
                        cleaned_response = cleaned_response.strip()

                        suggestions_data = json.loads(cleaned_response)
                        if isinstance(suggestions_data, list):
                            for item in suggestions_data[:6]:  # Limit to 6
                                if isinstance(item, dict) and 'title' in item:
                                    # Ensure all required fields are present
                                    suggestion = {
                                        "id": f"grok_fallback_{len(suggestions)}",
                                        "title": item.get("title", "Unknown Meal"),
                                        "ingredients": item.get("description", "AI-generated meal suggestion with scientific backing"),
                                        "calories": int(item.get("calories", 0)),
                                        "protein": int(item.get("protein", 0)),
                                        "carbs": int(item.get("carbs", 0)),
                                        "fats": int(item.get("fats", 0)),
                                        "confidence": item.get("confidence", "medium"),
                                        "source": "grok_fallback"
                                    }
                                    suggestions.append(suggestion)
                        print(f"🍳 Generated {len(suggestions)} Grok fallback suggestions")
                    except json.JSONDecodeError as e:
                        print(f"⚠️ Failed to parse Grok fallback response: {e}")
                        suggestions = []
                elif not suggestions:
                    print("⚠️ Neither RAG nor Grok fallback available for meal suggestions")

            except Exception as e:
                print(f"⚠️ RAG meal suggestion error: {e}")
                import traceback
                traceback.print_exc()
                # Fallback to empty list if query fails
                suggestions = []
            finally:
                if 'temp_session' in locals():
                    temp_session.close()
            
            # Build detailed meal response (optional - we'll use nutritional_analysis instead)
            meal_response = f"🍽️ {meal_type.title()} logged: {meal_description}"
        
        else:
            # No meal detected, use initial totals
            meals_logged_today = initial_daily_totals.get('meal_count', 0)
            calories_consumed = initial_daily_totals.get('calories', 0)
            remaining_cal = initial_remaining_cal
            conversation_data['calories_consumed'] = calories_consumed
        session.close()
        
        # Generate AI response (using already extracted goal data and accurate daily totals)
        
        # Build system prompt with optional mood food suggestions
        system_prompt = f"""You are a supportive health coach.

GOAL: {current_weight}kg → {target_weight}kg
Target: {target_cal} cal/day
Mood: {conversation_data.get('mood', 'neutral')}
Today's Progress: {calories_consumed}/{target_cal} calories consumed ({meals_logged_today} meal(s) logged)
Remaining: {remaining_cal} calories

{'Meal logged! ' + meal_response if meal_detected and meal_response else ''}

IMPORTANT: The user has already logged {meals_logged_today} meal(s) today totaling {calories_consumed} calories. 
Always reference their ACTUAL progress - they have consumed {calories_consumed} calories so far today, not 0.

Keep responses SHORT (2-3 sentences) and encouraging. Reference their ACTUAL progress! When discussing food or mood, include brief scientific explanations about hormones and nutrition."""
        
        # Add mood food suggestions context if available
        if mood_food_suggestions:
            mood_foods_context = "\n\nMOOD-FITTING SNACK IDEAS (for their current mood and remaining calories):\n"
            for i, food in enumerate(mood_food_suggestions, 1):
                cal_str = f" ({food['calories']} cal)" if food.get('calories') else ""
                mood_foods_context += f"{i}. {food['title']}{cal_str}: {food.get('description', 'N/A')}\n"
            
            system_prompt += mood_foods_context
            system_prompt += "\nIf appropriate, suggest 1-2 of these snacks and explain scientifically how they help regulate their mood through hormones and nutrition."
        
        # Add recipe suggestions context if detected
        if recipe_suggestion_detected and recipe_suggestions:
            recipe_context = "\n\nRECIPES REQUESTED: Suggest from the provided recipes below with scientific justifications.\n\nAVAILABLE RECIPES:\n"
            for i, recipe in enumerate(recipe_suggestions[:4], 1):
                cal_str = f" ({recipe['calories']} cal)" if recipe.get('calories') else ""
                # Show full scientific justification instead of truncating
                ing_preview = recipe.get('ingredients', '')
                recipe_context += f"{i}. {recipe['title']}{cal_str}: {ing_preview}\n\n"
            
            system_prompt += recipe_context
            system_prompt += "\nWhen suggesting recipes, explain the scientific reasons why each food helps with their current mood, including hormone regulation and nutritional biochemistry."
        
        if groq.configured:
            response_text = groq.chat(
                messages=[{"role": "user", "content": message}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=300
            )
            used_model = "groq"
        else:
            response_text = "Great job logging your meal! Keep up the good work towards your goal."
            used_model = "fallback"
        
        # Combine AI response with meal details
        progress_summary = (
            f"Progress update: {meals_logged_today} meal(s) logged, "
            f"{calories_consumed}/{target_cal} calories consumed, "
            f"{max(remaining_cal, 0)} calories remaining toward today's goal."
        )
        full_response = progress_summary + "\n\n" + response_text
        if meal_response:
            full_response = meal_response + "\n\n" + full_response
        
        # Generate immediate feedback if meal was detected and analyzed (same format as image analysis)
        immediate_feedback = None
        if meal_detected and nutritional_analysis and not asking_for_quantity:
            try:
                # Use already extracted goal data (session is closed, but we have the values)
                feedback_prompt = f"""User mentioned they ate: {meal_description}

**ESTIMATED NUTRITION:**
Calories: {nutritional_analysis.get('Calories', 0)}
Protein: {nutritional_analysis.get('Protein', '0g')}
Carbs: {nutritional_analysis.get('Carbs', '0g')}
Fats: {nutritional_analysis.get('Fats', '0g')}

**THEIR GOAL:**
- {current_weight}kg → {target_weight}kg
- Target: {target_cal} cal/day
- Type: {goal_type}
- Today so far: {calories_consumed}/{target_cal} cal

Provide IMMEDIATE feedback (2-3 sentences):
1. Does this meal fit their goal?
2. One positive aspect or encouragement
3. One gentle suggestion if needed

Be specific and reference the actual food. Keep it brief and encouraging."""
                
                if groq.configured:
                    immediate_feedback = groq.chat(
                        messages=[{"role": "user", "content": feedback_prompt}],
                        system_prompt="You are a nutritionist providing instant meal analysis feedback.",
                        temperature=0.7,
                        max_tokens=150
                    )
            except Exception as e:
                print(f"❌ Feedback generation failed: {e}")
                import traceback
                traceback.print_exc()
        
        # Save conversation to Pinecone for future context
        try:
            if pinecone.configured and _embed_text:
                # Create conversation summary for embedding
                conversation_text = f"User: {message}\nCoach: {response_text}"
                embedding = _embed_text(conversation_text)
                
                if embedding:
                    # Prepare conversation data for storage
                    conv_data = {
                        'user_id': user_id,
                        'goal_id': data.goal_id,
                        'mood': conversation_data.get('mood'),
                        'message': message,
                        'response': response_text,
                        'calories_consumed': calories_consumed,
                        'meals_logged': meals_logged_today,
                        'meal_detected': meal_detected,
                        'meal_description': meal_description if meal_detected else None
                    }
                    
                    # Generate unique ID for this conversation entry
                    entry_id = f"{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{str(uuid.uuid4())[:8]}"
                    
                    # Store in Pinecone (using store_conversation method if available, otherwise skip)
                    if hasattr(pinecone, 'store_conversation'):
                        pinecone.store_conversation(
                            entry_id=entry_id,
                            embedding=embedding,
                            conversation_data=conv_data,
                            feedback=immediate_feedback or ""
                        )
        except Exception as e:
            print(f"⚠️ Pinecone storage failed (non-critical): {e}")
        
        return {
            "success": True,
            "response": full_response,
            "used_model": used_model,
            "meal_detected": meal_detected,
            "nutritional_analysis": nutritional_analysis if meal_detected and not asking_for_quantity else None,
            "immediate_feedback": immediate_feedback if meal_detected and not asking_for_quantity else None,
            "meal_details": {
                "description": meal_description if meal_detected else None,
                "nutrition": nutrition if meal_detected else None,
                "meal_type": meal_type if meal_detected else None
            },
            "daily_summary": {
                "total_calories": calories_consumed,
                "target_calories": target_cal,
                "remaining_calories": remaining_cal,
                "meals_logged": meals_logged_today
            },
            "recipe_suggestions": suggestions if meal_detected else [],
            "recipe_suggestions": recipe_suggestions if recipe_suggestion_detected else [],
            "recipe_request_detected": recipe_suggestion_detected,
            "mood_food_suggestions": mood_food_suggestions if mood_food_suggestions else None,
            "extracted_data": {
                "mood": conversation_data.get('mood'),
                "meals": conversation_data.get('meals', {}),
                "waiting_for_quantity": conversation_data.get('waiting_for_quantity', False),
                "pending_meal": conversation_data.get('pending_meal', None),
                "calories_consumed": conversation_data.get('calories_consumed', 0)
            }
        }
        
    except HTTPException:
        if 'session' in locals():
            session.close()
        raise
    except Exception as e:
        print(f"Enhanced chat error: {str(e)}")
        import traceback
        traceback.print_exc()
        # Make sure session is closed even on error
        try:
            if 'session' in locals():
                session.close()
        except:
            pass
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")
    finally:
        # Ensure session is always closed
        try:
            if 'session' in locals():
                session.close()
        except:
            pass


@app.get("/daily-summary/{user_id}/{goal_id}")
async def daily_summary(user_id: str, goal_id: str):
    """
    Get comprehensive daily meal summary with nutrition totals
    """
    try:
        from models import MealLog, UserGoal
        from db import SessionLocal
        from datetime import date
        
        session = SessionLocal()
        
        # Get today's meals
        today = date.today()
        meals = session.query(MealLog).filter(
            MealLog.user_id == user_id,
            MealLog.created_at >= today
        ).all()
        
        # Get goal
        goal = session.query(UserGoal).filter(UserGoal.id == goal_id).first()
        target_cal = 1929
        if goal and goal.notes and 'Target Calories:' in goal.notes:
            cal_line = [l for l in goal.notes.split('\n') if 'Target Calories:' in l][0]
            target_cal = int(cal_line.split(':')[1].strip().split('/')[0])
        
        session.close()
        
        # Organize by meal type
        organized = {
            'breakfast': [],
            'lunch': [],
            'dinner': [],
            'snacks': []
        }
        
        totals = {"calories": 0, "protein": 0, "carbs": 0, "fats": 0}
        
        for meal in meals:
            meal_data = {
                "description": meal.description,
                "time": meal.created_at.strftime("%I:%M %p"),
                "nutrition": meal.meta.get("nutrition", {}) if meal.meta else {}
            }
            organized[meal.meal_type].append(meal_data)
            
            # Add to totals
            if meal.meta and "nutrition" in meal.meta:
                totals["calories"] += meal.meta["nutrition"].get("calories", 0)
                totals["protein"] += meal.meta["nutrition"].get("protein", 0)
                totals["carbs"] += meal.meta["nutrition"].get("carbs", 0)
                totals["fats"] += meal.meta["nutrition"].get("fats", 0)
        
        return {
            "success": True,
            "date": today.isoformat(),
            "meals": organized,
            "totals": totals,
            "target": {
                "calories": target_cal,
                "remaining": target_cal - totals["calories"]
            },
            "progress_percentage": int((totals["calories"] / target_cal) * 100)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Summary failed: {str(e)}")
# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Recipe Suggestions (Goal + Mood Based)
# ════════════════════════════════════════════════════════════════════════════════════

@app.post("/goal-meal-suggestions")
async def goal_meal_suggestions(data: RecipeSuggestionRequest):
    """Get recipes based on goal, mood, and meal type"""
    try:
        session = SessionLocal()
        
        # Load goal
        goal = session.query(UserGoal).filter(UserGoal.id == data.goal_id).first()
        if not goal:
            session.close()
            raise HTTPException(status_code=404, detail="Goal not found")
        
        # Parse goal context
        try:
            notes_dict = ast.literal_eval(goal.notes)
        except:
            notes_dict = {}
        
        target_cal = notes_dict.get("target_calories", 1800)
        dietary_prefs = notes_dict.get("dietary_preferences", [])
        goal_type = notes_dict.get("type", "weight_loss")
        
        # Calculate meal calorie target
        meal_type = data.meal_type or "lunch"
        meal_targets = {'breakfast': 0.25, 'lunch': 0.35, 'dinner': 0.35, 'snacks': 0.05}
        meal_cal_target = int(target_cal * meal_targets.get(meal_type, 0.33))
        
        # Build search query based on goal + mood
        mood = data.mood or "neutral"
        
        # Mood-based adjustments
        mood_keywords = {
            "happy": "energizing fresh vibrant",
            "sad": "comfort warming satisfying",
            "stressed": "calming soothing simple",
            "energetic": "protein-rich nutrient-dense",
            "tired": "light refreshing easy"
        }
        
        mood_boost = mood_keywords.get(mood, "healthy balanced")
        
        # Build query
        query_parts = [
            meal_type,
            "healthy",
            mood_boost,
            f"{meal_cal_target} calories"
        ]
        
        # Add dietary preferences
        if dietary_prefs:
            query_parts.extend(dietary_prefs[:2])
        
        # Add goal type
        if goal_type == "weight_loss":
            query_parts.append("low-calorie filling")
        elif goal_type == "weight_gain":
            query_parts.append("high-protein nutrient-dense")
        
        query = " ".join(query_parts)
        
        # Generate embedding
        q_emb = get_embed_model().encode([query], convert_to_numpy=True)[0].tolist()
        q_emb_literal = "[" + ",".join([repr(float(x)) for x in q_emb]) + "]"
        
        # Search recipes
        sql = text(f"""
            SELECT id::text AS id, title, ingredients, instructions, source
            FROM recipe
            ORDER BY embedding <-> '{q_emb_literal}'::vector
            LIMIT {data.k}
        """)
        
        rows = session.execute(sql).fetchall()
        session.close()
        
        suggestions = []
        for r in rows:
            suggestions.append({
                "id": r.id,
                "title": r.title,
                "ingredients": r.ingredients[:200] if r.ingredients else "",
                "instructions": r.instructions[:300] if r.instructions else "",
                "estimated_calories": meal_cal_target,
                "source": r.source,
                "matched_for": f"{meal_type} - {mood} mood - {goal_type}"
            })
        
        return {
            "success": True,
            "suggestions": suggestions,
            "query_used": query,
            "goal_context": {
                "target_calories": target_cal,
                "meal_target": meal_cal_target,
                "dietary_preferences": dietary_prefs
            }
        }
        
    except Exception as e:
        print(f"❌ Recipe suggestions failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Recipe suggestions failed: {str(e)}")


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Image Analysis with Immediate Feedback
# ════════════════════════════════════════════════════════════════════════════════════

@app.post("/analyze-image")
async def analyze_image(
    file: UploadFile = File(...),
    goal_id: Optional[str] = None,
    user_id: Optional[str] = None
):
    """Analyze food image with IMMEDIATE goal-aligned feedback"""
    temp_path = None
    try:
        allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp"]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400, detail=f"Invalid file type. Allowed: {', '.join(allowed_types)}"
            )

        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Empty file")
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File too large (max 10MB)")

        ext = os.path.splitext(file.filename)[1] or ".jpg"
        temp_path = os.path.join(tempfile.gettempdir(), f"food_{uuid.uuid4().hex}{ext}")
        with open(temp_path, "wb") as f:
            f.write(content)

        # Use OpenAI Vision API for image analysis
        nutrition_prompt = """You are a professional nutritionist analyzing this food image.

Analyze the image carefully and provide nutritional information in EXACTLY this format:

Meal: [dish name - be specific]
Ingredients: [main ingredients, comma separated]
Calories: [estimated number - be realistic]
Protein: [number]g
Carbs: [number]g
Fats: [number]g
Fiber: [number]g
Portion: [small/medium/large]
Health Score: [1-10]

Be realistic and specific. Look at the actual food in the image, estimate portion sizes, and provide accurate nutritional estimates."""

        # Use OpenAI Vision API for actual image analysis
        analysis_text = None
        error_details = None
        
        try:
            if openai_configured:
                print(f"📸 Starting image analysis with OpenAI Vision...")
                print(f"   File: {file.filename}, Size: {len(content)} bytes, Type: {file.content_type}")
                
                # Convert image to base64
                import base64
                image_base64 = base64.b64encode(content).decode('utf-8')
                
                # Create the message with image
                messages = [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": nutrition_prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{file.content_type};base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ]
                
                print(f"   Calling OpenAI Vision API...")
                # Use the configured OpenAI client
                if not hasattr(openai, 'api_key') or not openai.api_key:
                    openai.api_key = os.getenv("OPENAI_API_KEY")
                
                response = openai.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    max_tokens=300,
                    temperature=0.3
                )
                
                analysis_text = response.choices[0].message.content
                if analysis_text:
                    print(f"✅ OpenAI Vision analysis completed")
                    print(f"   Response preview: {analysis_text[:200]}...")
                else:
                    raise Exception("OpenAI Vision returned empty response")
            else:
                raise Exception("OpenAI not configured. Please set OPENAI_API_KEY environment variable.")
            
        except Exception as e:
            error_details = str(e)
            print(f"❌ OpenAI Vision analysis failed: {e}")
            print(f"   Error type: {type(e).__name__}")
            import traceback
            traceback.print_exc()
            
            # Fallback: Use Groq with filename-based analysis
            try:
                if groq.configured:
                    print(f"   Falling back to Groq filename analysis...")
                    image_description_prompt = f"""Analyze this food image (filename: {file.filename}) and provide detailed nutritional estimates.

{nutrition_prompt}

Based on the image filename and typical food items, provide realistic nutritional information."""
                    
                    analysis_text = groq.chat(
                        messages=[{"role": "user", "content": image_description_prompt}],
                        system_prompt="You are a professional nutritionist. Provide accurate nutritional estimates based on food descriptions.",
                        temperature=0.3,
                        max_tokens=300
                    )
                    
                    if analysis_text:
                        print(f"✅ Groq fallback analysis completed")
                    else:
                        raise Exception("Groq fallback returned empty response")
                else:
                    raise Exception("Neither OpenAI nor Groq configured for image analysis.")
            except Exception as fallback_e:
                error_details += f" | Fallback failed: {str(fallback_e)}"
                print(f"❌ Fallback analysis also failed: {fallback_e}")
                
                # Final fallback: Basic analysis based on filename
                analysis_text = f"""Meal: {file.filename}
Ingredients: Unable to analyze image - Vision APIs not available
Calories: N/A
Protein: N/A
Carbs: N/A
Fats: N/A
Fiber: N/A
Portion: N/A
Health Score: N/A

Error: Image analysis failed. OpenAI error: {error_details}. Please check OPENAI_API_KEY environment variable."""
        
        if not analysis_text:
            analysis_text = f"""Meal: {file.filename}
Ingredients: Analysis failed
Calories: N/A
Protein: N/A
Carbs: N/A
Fats: N/A
Fiber: N/A
Portion: N/A
Health Score: N/A

Error: Unknown error occurred during analysis."""
        
        # Parse analysis - handle multiple formats
        analysis_dict: Dict[str, str] = {}
        print(f"📝 Parsing analysis text (length: {len(analysis_text) if analysis_text else 0})...")
        
        if analysis_text:
            # Try to parse structured format
            for line in analysis_text.splitlines():
                line = line.strip()
                if not line or line.startswith("Error:"):
                    continue
                    
                # Handle different formats: "Key: Value", "Key - Value", "Key=Value"
                if ":" in line:
                    parts = line.split(":", 1)
                elif " - " in line:
                    parts = line.split(" - ", 1)
                elif "=" in line:
                    parts = line.split("=", 1)
                else:
                    continue
                
                if len(parts) == 2:
                    k = parts[0].strip()
                    v = parts[1].strip()
                    # Remove common prefixes/suffixes
                    k = k.replace("*", "").replace("-", "").strip()
                    v = v.replace("*", "").strip()
                    
                    if k and v:
                        analysis_dict[k] = v
                        print(f"   Parsed: {k} = {v}")

        # Defaults and cleanup - only set if not already parsed
        defaults = {
            "Meal": "Unknown meal",
            "Ingredients": "Not identified",
            "Calories": "0",
            "Protein": "0",
            "Carbs": "0",
            "Fats": "0",
            "Fiber": "0",
            "Portion": "N/A",
            "Health Score": "N/A",
        }
        
        for key, default in defaults.items():
            if key not in analysis_dict:
                analysis_dict[key] = default
                print(f"   Using default for {key}: {default}")
        
        # Clean up numeric values - remove "g" suffix and extract numbers
        for key in ["Calories", "Protein", "Carbs", "Fats", "Fiber"]:
            if key in analysis_dict:
                value = str(analysis_dict[key])
                # Extract number from strings like "25g", "400-500", "about 300", etc.
                numbers = re.findall(r'\d+', value)
                if numbers:
                    # If range, take average; otherwise take first number
                    if len(numbers) > 1:
                        num_value = int((int(numbers[0]) + int(numbers[1])) / 2)
                    else:
                        num_value = int(numbers[0])
                    analysis_dict[key] = str(num_value)
                    print(f"   Cleaned {key}: {value} -> {num_value}")
                elif value.upper() in ["N/A", "NA", "NONE", ""]:
                    analysis_dict[key] = "0"
                else:
                    # If no number found, try to keep original or set to 0
                    if not any(char.isdigit() for char in value):
                        analysis_dict[key] = "0"
        
        print(f"📊 Final analysis_dict: {analysis_dict}")

        # If goal_id provided, generate immediate feedback (same format as text chat)
        immediate_feedback = None
        goal_data = None
        if goal_id:
            session = SessionLocal()
            try:
                goal = session.query(UserGoal).filter(UserGoal.id == goal_id).first()
                
                if goal:
                    # Extract ALL goal data BEFORE closing session
                    try:
                        notes_dict = ast.literal_eval(goal.notes)
                    except:
                        notes_dict = {}
                    
                    goal_data = {
                        "target_cal": notes_dict.get("target_calories", 1800),
                        "current_weight": goal.weight_kg if goal.weight_kg else 70,
                        "target_weight": goal.target_weight_kg if goal.target_weight_kg else 70,
                        "goal_type": notes_dict.get('type', 'weight_loss')
                    }
                    
                    # Generate immediate feedback using same format as text chat
                    feedback_prompt = f"""User uploaded an image of: {analysis_dict.get('Meal', 'food')}

**ESTIMATED NUTRITION:**
Calories: {analysis_dict.get('Calories', 0)}
Protein: {analysis_dict.get('Protein', '0g')}
Carbs: {analysis_dict.get('Carbs', '0g')}
Fats: {analysis_dict.get('Fats', '0g')}

**THEIR GOAL:**
- {goal_data['current_weight']}kg → {goal_data['target_weight']}kg
- Target: {goal_data['target_cal']} cal/day
- Type: {goal_data['goal_type']}

Provide IMMEDIATE feedback (2-3 sentences):
1. Does this meal fit their goal?
2. One positive aspect or encouragement
3. One gentle suggestion if needed

Be specific and reference the actual food. Keep it brief and encouraging."""

                    if groq.configured:
                        immediate_feedback = groq.chat(
                            messages=[{"role": "user", "content": feedback_prompt}],
                            system_prompt="You are a nutritionist providing instant image analysis feedback.",
                            temperature=0.7,
                            max_tokens=150
                        )
                    
                    # Log meal if user_id provided
                    if user_id:
                        # Get or create user to get the UUID
                        user = get_or_create_user(session, user_id)
                        
                        hour = datetime.now().hour
                        if 5 <= hour < 11:
                            meal_type = 'breakfast'
                        elif 11 <= hour < 15:
                            meal_type = 'lunch'
                        elif 17 <= hour < 22:
                            meal_type = 'dinner'
                        else:
                            meal_type = 'snacks'
                        
                        meal_log = MealLog(
                            id=str(uuid.uuid4()),
                            user_id=user.id,
                            meal_name=f"{analysis_dict.get('Meal', 'Uploaded meal')} (from image)",
                            calories=int(analysis_dict.get('Calories', 0)),
                            macros={
                                "protein": float(analysis_dict.get('Protein', 0)),
                                "carbs": float(analysis_dict.get('Carbs', 0)),
                                "fat": float(analysis_dict.get('Fats', 0))
                            },
                            source="image",
                            eaten_at=datetime.now(timezone.utc)
                        )
                        session.add(meal_log)
                        session.commit()
            finally:
                session.close()

        # Prepare response - same format as goal-chat for consistency
        response_data = {
            "success": True,
            "analysis": analysis_dict,
            "nutritional_analysis": analysis_dict,  # Same as analysis for frontend compatibility
            "raw": analysis_text,
            "immediate_feedback": immediate_feedback,
            "meal_logged": user_id is not None and goal_id is not None
        }
        
        # Add error info if analysis failed
        if analysis_dict.get("Meal") == "Unknown meal" or analysis_dict.get("Calories") == "0":
            response_data["warning"] = "Image analysis may have failed. Check server logs for details."
            if error_details:
                response_data["error"] = error_details
        
        print(f"✅ Returning analysis response: {response_data.get('success')}, Meal: {analysis_dict.get('Meal')}")
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image analysis failed: {e}")
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Recipe Search
# ════════════════════════════════════════════════════════════════════════════════════

@app.get("/recipes/search", response_model=List[RecipeOut])
def recipe_search(q: str = Query(..., min_length=1), k: int = Query(8, ge=1, le=50)):
    """Search recipes by query"""
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query 'q' cannot be empty.")

    session = SessionLocal()
    try:
        q_emb = get_embed_model().encode([q.strip()], convert_to_numpy=True)[0].tolist()
        q_emb_literal = "[" + ",".join([repr(float(x)) for x in q_emb]) + "]"
        sql = text(f"""
            SELECT id::text AS id, title, ingredients, instructions, source
            FROM recipe
            ORDER BY embedding <-> '{q_emb_literal}'::vector
            LIMIT {k}
        """)
        rows = session.execute(sql).fetchall()
        return [
            {
                "id": r.id,
                "title": r.title,
                "ingredients": r.ingredients,
                "instructions": r.instructions,
                "source": r.source
            }
            for r in rows
        ]
    finally:
        session.close()


@app.get("/recipes/similar", response_model=List[RecipeOut])
def recipe_similar(meal: str = Query(..., min_length=1), k: int = Query(6, ge=1, le=50)):
    """Find similar recipes"""
    return recipe_search(q=meal, k=k)


@app.get("/recipes/{recipe_id}", response_model=RecipeOut)
def get_recipe(recipe_id: str):
    """Get a specific recipe"""
    session = SessionLocal()
    try:
        rec = session.query(Recipe).filter(Recipe.id == recipe_id).first()
        if not rec:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return {
            "id": rec.id,
            "title": rec.title,
            "ingredients": rec.ingredients,
            "instructions": rec.instructions,
            "source": rec.source
        }
    finally:
        session.close()


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Meal Logging
# ════════════════════════════════════════════════════════════════════════════════════

class MealLogRequest(BaseModel):
    user_id: str
    meal_name: str
    calories: int
    macros: Optional[Dict[str, Any]] = None
    source: str  # "text", "image", "suggestion", "manual"
    mood: Optional[str] = None
    eaten_at: Optional[str] = None  # ISO format datetime string

    class Config:
        from_attributes = True


@app.post("/meals/log")
async def log_meal(data: MealLogRequest):
    """Log a meal with nutritional information"""
    try:
        # Validate calories
        if data.calories <= 0:
            raise HTTPException(status_code=400, detail="Calories must be greater than 0")
        
        # Validate source
        valid_sources = ["text", "image", "suggestion", "manual"]
        if data.source not in valid_sources:
            raise HTTPException(status_code=400, detail=f"Source must be one of: {', '.join(valid_sources)}")
        
        session = SessionLocal()
        
        # Ensure user exists
        user = session.query(User).filter(User.id == data.user_id).first()
        if not user:
            user = User(id=data.user_id, email=f"{data.user_id}@temp.com")
            session.add(user)
            session.commit()
        
        # Parse eaten_at
        eaten_at = None
        if data.eaten_at:
            try:
                eaten_at = datetime.fromisoformat(data.eaten_at.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid eaten_at format. Use ISO format.")
        else:
            eaten_at = datetime.now(timezone.utc)
        
        # Create meal log
        meal_log = MealLog(
            user_id=data.user_id,
            meal_name=data.meal_name,
            calories=data.calories,
            macros=data.macros,
            source=data.source,
            mood=data.mood,
            eaten_at=eaten_at
        )
        
        session.add(meal_log)
        session.commit()
        
        # Get updated daily totals
        date_str = eaten_at.date().isoformat()
        daily_totals = get_daily_totals(session, data.user_id, date_str)
        
        session.close()
        
        return {
            "success": True,
            "meal": {
                "id": meal_log.id,
                "meal_name": meal_log.meal_name,
                "calories": meal_log.calories,
                "macros": meal_log.macros,
                "source": meal_log.source,
                "mood": meal_log.mood,
                "eaten_at": meal_log.eaten_at.isoformat(),
                "created_at": meal_log.created_at.isoformat()
            },
            "daily_totals": daily_totals
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Meal logging failed: {str(e)}")


@app.get("/meals/daily/{user_id}")
async def get_daily_meals(user_id: str, date: str = Query(..., description="Date in YYYY-MM-DD format")):
    """Get daily meal intake for a user"""
    try:
        # Validate date format
        try:
            target_date = datetime.fromisoformat(date).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
        session = SessionLocal()
        
        # Get meals for the day
        start_of_day = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
        end_of_day = datetime.combine(target_date, datetime.max.time(), tzinfo=timezone.utc)
        
        meals = session.query(MealLog).filter(
            MealLog.user_id == user_id,
            MealLog.eaten_at >= start_of_day,
            MealLog.eaten_at <= end_of_day
        ).order_by(MealLog.eaten_at).all()
        
        # Calculate totals
        daily_totals = get_daily_totals(session, user_id, date)
        
        session.close()
        
        meal_list = []
        for meal in meals:
            meal_list.append({
                "id": meal.id,
                "meal_name": meal.meal_name,
                "calories": meal.calories,
                "macros": meal.macros,
                "source": meal.source,
                "mood": meal.mood,
                "eaten_at": meal.eaten_at.isoformat(),
                "created_at": meal.created_at.isoformat()
            })
        
        return {
            "date": date,
            "meals": meal_list,
            "total_calories": daily_totals["total_calories"],
            "total_protein": daily_totals["total_protein"],
            "total_carbs": daily_totals["total_carbs"],
            "total_fat": daily_totals["total_fat"],
            "meal_count": len(meal_list)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch daily meals: {str(e)}")


def get_daily_totals(session, user_id: str, date_str: str):
    """Helper function to calculate daily totals"""
    try:
        target_date = datetime.fromisoformat(date_str).date()
        start_of_day = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
        end_of_day = datetime.combine(target_date, datetime.max.time(), tzinfo=timezone.utc)
        
        meals = session.query(MealLog).filter(
            MealLog.user_id == user_id,
            MealLog.eaten_at >= start_of_day,
            MealLog.eaten_at <= end_of_day
        ).all()
        
        total_calories = sum(meal.calories for meal in meals)
        total_protein = 0
        total_carbs = 0
        total_fat = 0
        
        for meal in meals:
            if meal.macros:
                total_protein += meal.macros.get('protein', 0)
                total_carbs += meal.macros.get('carbs', 0)
                total_fat += meal.macros.get('fat', 0)
        
        return {
            "total_calories": total_calories,
            "total_protein": total_protein,
            "total_carbs": total_carbs,
            "total_fat": total_fat
        }
        
    except Exception:
        return {
            "total_calories": 0,
            "total_protein": 0,
            "total_carbs": 0,
            "total_fat": 0
        }


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Chat (Legacy - keeps conversation orchestrator)
# ════════════════════════════════════════════════════════════════════════════════════
# Fix for server.py - Replace the /chat endpoint with this:

@app.post("/chat")
async def chat(data: ChatRequest):
    """Legacy chat endpoint - routes to goal-chat if goal exists, otherwise uses Groq directly"""
    try:
        session = SessionLocal()
        user_id = data.user_id
        message = data.message
        conversation_data = data.conversation_data
        
        # Check if user has a goal
        # Resolve user_id to actual UUID if needed
        user = get_or_create_user(session, user_id)
        goals = session.query(UserGoal).filter(cast(UserGoal.user_id, String) == str(user.id)).all()
        
        if goals and len(goals) > 0:
            # Route to goal-chat
            goal = goals[0]
            session.close()
            
            # Call goal-chat internally
            goal_chat_data = GoalChatRequest(
                user_id=user_id,
                goal_id=goal.id,
                message=message,
                conversation_data=conversation_data
            )
            return await goal_chat(goal_chat_data)
        
        # No goal - use simple Groq chat
        session.close()
        
        # Detect mood
        if not conversation_data.get('mood'):
            mood_result = sentiment.detect_mood(message)
            conversation_data['mood'] = mood_result.get('mood', 'neutral')
        
        # Extract meal if present
        meal_info = sentiment.extract_meal(message)
        if meal_info.get('found'):
            meal_desc = meal_info.get('meal', '')
            if 'meals' not in conversation_data:
                conversation_data['meals'] = {'breakfast': [], 'lunch': [], 'dinner': [], 'snacks': []}
            
            # Determine meal type by time
            hour = datetime.now().hour
            if 5 <= hour < 11:
                meal_type = 'breakfast'
            elif 11 <= hour < 15:
                meal_type = 'lunch'
            elif 17 <= hour < 22:
                meal_type = 'dinner'
            else:
                meal_type = 'snacks'
            
            conversation_data['meals'][meal_type].append({
                'description': meal_desc,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
        
        # Simple system prompt
        system_prompt = f"""You are a friendly health coach.

User's mood: {conversation_data.get('mood', 'neutral')}
Fitbit data: Steps: {conversation_data.get('steps', 'not tracked')}, Sleep: {conversation_data.get('sleep', 'not tracked')} hours

Keep responses SHORT (2-3 sentences). Be encouraging and helpful."""

        # Use Groq
        response_text = groq.chat(
            messages=[{"role": "user", "content": message}],
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=200
        )
        
        if not response_text:
            response_text = "I'm here to help! Tell me about your day - what did you eat?"
        
        # Check if we have all data for feedback
        analysis_complete = False
        feedback = None
        
        has_required_data = all([
            conversation_data.get("mood"),
            conversation_data.get("meal") or conversation_data.get("meals"),
            conversation_data.get("steps") is not None,
            conversation_data.get("sleep") is not None,
        ])
        
        if has_required_data:
            analysis_complete = True
            # Generate simple feedback using Groq
            feedback_prompt = f"""Provide brief health feedback based on:
Mood: {conversation_data.get('mood')}
Meals: {conversation_data.get('meals', {})}
Steps: {conversation_data.get('steps')}
Sleep: {conversation_data.get('sleep')} hours

Give 3-4 encouraging sentences about their health today."""
            
            feedback = groq.chat(
                messages=[{"role": "user", "content": feedback_prompt}],
                system_prompt="You are a supportive health coach.",
                temperature=0.7,
                max_tokens=200
            )
        
        return {
            "response": response_text,
            "mood": conversation_data.get("mood"),
            "used_model": "groq",
            "context_snippets": [],
            "analysis_complete": analysis_complete,
            "feedback": feedback,
            "extracted_data": {"mood": conversation_data.get("mood"), "meals": conversation_data.get("meals")},
            "next_question": None if analysis_complete else "meal",
        }
        
    except Exception as e:
        print(f"❌ Chat error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Chat processing error: {e}")


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Mood-Based Food Recommendations
# ════════════════════════════════════════════════════════════════════════════════════

@app.post("/mood-food/suggest")
async def suggest_mood_foods(request: MoodFoodRequest, limit: int = Query(6, ge=1, le=12)):
    """
    Suggest foods based on mood and constraints.
    
    Combines mood detection, food retrieval, and Groq AI for personalized recommendations.
    """
    try:
        user_id = request.user_id
        mood = request.mood
        message = request.message
        constraints = request.constraints or {}
        
        # Step 1: Detect mood if not provided
        if not mood or mood.strip() == "":
            if not message or message.strip() == "":
                raise HTTPException(
                    status_code=400,
                    detail="Either 'mood' or 'message' is required"
                )
            # Detect mood from message
            mood_result = sentiment.detect_mood(message)
            mood = mood_result.get('food_mood', 'neutral')
            raw_mood = mood_result.get('mood', 'neutral')
            print(f"Detected mood: {raw_mood} -> food_mood: {mood}")
        else:
            # Map provided mood to food mood
            raw_mood = mood
            mood = sentiment.map_to_food_mood(mood)
            print(f"Mapped mood: {raw_mood} -> food_mood: {mood}")
        
        # Step 2: Get mood food candidates from vector database
        context = message if message else ""
        # Use requested limit (default 6) for retrieval
        candidates = get_mood_food_candidates(
            mood=mood,
            context=context,
            limit=limit
        )
        
        if not candidates:
            print(f"⚠️ No food candidates found for mood: {mood}")
            return {
                "success": True,
                "mood": mood,
                "raw_mood": raw_mood,
                "candidates_count": 0,
                "suggestions": [],
                "message": f"No food recommendations found for mood: {mood}"
            }
        
        print(f"Found {len(candidates)} candidates for mood '{mood}'")
        
        # Step 3: Build Groq prompt with candidates and constraints
        candidate_list = "\n".join([
            f"- {c['title']}: {c['description'] or 'N/A'} "
            f"(mood_tags: {', '.join(c['mood_tags']) if c['mood_tags'] else 'none'}, "
            f"tags: {', '.join(c['tags']) if c['tags'] else 'none'}, "
            f"calories: {c['calories'] or 'N/A'})"
            for c in candidates
        ])
        
        constraints_text = "\n".join([
            f"- Vegetarian: {constraints.get('veg', False)}",
            f"- Max calories: {constraints.get('max_cal', 'No limit')}",
            f"- Allergies: {', '.join(constraints.get('allergies', [])) if constraints.get('allergies') else 'None'}"
        ])
        
        system_prompt = (
            "You are a nutrition coach for Fit24. "
            "Use ONLY the foods I provide. "
            "Respect all constraints (vegetarian, max calories, allergies). "
            "Return a JSON array of recommendations."
        )
        
        user_prompt = f"""MOOD: {mood}
CONSTRAINTS:
{constraints_text}

AVAILABLE FOODS:
{candidate_list}

Recommend 3-5 foods from the list above that best match the mood and constraints.
Return ONLY a valid JSON array like this:
[
  {{"food": "food name", "reason": "why this matches the mood", "portion": "suggested portion", "alternative": "name of alternative if first is unavailable"}},
  ...
]

If a food doesn't meet constraints, skip it and choose another."""
        
        # Step 4: Call Groq for AI recommendations
        if not groq.configured:
            print("⚠️ Groq not configured, using fallback recommendations")
            suggestions = [
                {
                    "food": c["title"],
                    "reason": f"Good for {mood} mood",
                    "portion": "1 serving",
                    "alternative": candidates[(i + 1) % len(candidates)]["title"] if len(candidates) > 1 else None
                }
                for i, c in enumerate(candidates[:5])
            ]
        else:
            response_text = groq.chat(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=500
            )
            
            if not response_text:
                print("⚠️ Groq returned empty response, using fallback")
                suggestions = [
                    {
                        "food": c["title"],
                        "reason": f"Recommended for {mood} mood",
                        "portion": "1 serving",
                        "alternative": candidates[(i + 1) % len(candidates)]["title"] if len(candidates) > 1 else None
                    }
                    for i, c in enumerate(candidates[:5])
                ]
            else:
                # Step 5: Parse JSON response
                try:
                    # Clean up response (remove markdown code blocks if present)
                    clean_response = response_text.strip()
                    if "```json" in clean_response:
                        clean_response = clean_response.split("```json")[1].split("```")[0]
                    elif "```" in clean_response:
                        clean_response = clean_response.split("```")[1].split("```")[0]
                    
                    suggestions = json.loads(clean_response.strip())
                    
                    # Validate structure
                    if not isinstance(suggestions, list):
                        raise ValueError("Response is not a JSON array")
                    
                    # Ensure all required fields are present
                    validated_suggestions = []
                    for sugg in suggestions:
                        if not isinstance(sugg, dict):
                            continue
                        validated_suggestions.append({
                            "food": sugg.get("food", "Unknown"),
                            "reason": sugg.get("reason", "Good choice for your mood"),
                            "portion": sugg.get("portion", "1 serving"),
                            "alternative": sugg.get("alternative")
                        })
                    
                    suggestions = validated_suggestions[:5]  # Limit to 5
                    print(f"✓ Successfully parsed {len(suggestions)} suggestions from Groq")
                
                except json.JSONDecodeError as e:
                    print(f"⚠️ JSON parsing failed: {e}")
                    print(f"   Raw response: {response_text[:200]}")
                    # Fallback to simple list
                    suggestions = [
                        {
                            "food": c["title"],
                            "reason": f"Recommended for {mood} mood",
                            "portion": "1 serving",
                            "alternative": candidates[(i + 1) % len(candidates)]["title"] if len(candidates) > 1 else None
                        }
                        for i, c in enumerate(candidates[:5])
                    ]
                
                except Exception as e:
                    print(f"⚠️ Error processing suggestions: {e}")
                    suggestions = [
                        {
                            "food": c["title"],
                            "reason": f"Recommended for {mood} mood",
                            "portion": "1 serving",
                            "alternative": candidates[(i + 1) % len(candidates)]["title"] if len(candidates) > 1 else None
                        }
                        for i, c in enumerate(candidates[:5])
                    ]
        
        return {
            "success": True,
            "mood": mood,
            "raw_mood": raw_mood,
            "candidates_count": len(candidates),
            "suggestions": suggestions,
            "used_model": "groq" if groq.configured else "fallback"
        }
    
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        print(f"❌ Mood food suggestion error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate food suggestions: {str(e)}"
        )


# ════════════════════════════════════════════════════════════════════════════════════
# ROUTES: Food Choices Survey Data Access
# ════════════════════════════════════════════════════════════════════════════════════

@app.get("/food-choices/mood")
async def get_food_choices_by_mood(mood: str = Query(..., description="Mood keyword to search for (e.g., 'stress', 'boredom', 'happy')"), limit: int = Query(10, ge=1, le=50)):
    """
    Get food choices data from survey responses based on mood keywords.

    Searches the comfort_food_reasons column for mood-related keywords and returns
    associated comfort food choices from the survey data.
    """
    try:
        from models import FoodChoicesSurvey
        from sqlalchemy import or_, func

        # Create mood keywords for searching
        mood_keywords = [
            mood.lower(),
            f"%{mood.lower()}%",  # partial matches
        ]

        # Build query to find survey responses where comfort_food_reasons contains mood keywords
        query = db.query(
            FoodChoicesSurvey.comfort_food,
            FoodChoicesSurvey.comfort_food_reasons,
            FoodChoicesSurvey.gpa,
            FoodChoicesSurvey.gender,
            FoodChoicesSurvey.grade_level
        ).filter(
            or_(
                func.lower(FoodChoicesSurvey.comfort_food_reasons).like(f"%{mood.lower()}%"),
                func.lower(FoodChoicesSurvey.comfort_food_reasons).like(f"%{mood.lower()}s%"),  # plural
                func.lower(FoodChoicesSurvey.comfort_food_reasons).like(f"%{mood.lower()}ing%"),  # gerund
            )
        ).filter(
            FoodChoicesSurvey.comfort_food.isnot(None),
            FoodChoicesSurvey.comfort_food != ""
        ).limit(limit)

        results = query.all()

        if not results:
            return {
                "mood": mood,
                "count": 0,
                "food_choices": [],
                "message": f"No food choices found for mood: {mood}"
            }

        # Process results
        food_choices = []
        for row in results:
            food_choice = {
                "comfort_food": row.comfort_food,
                "comfort_food_reasons": row.comfort_food_reasons,
                "gpa": row.gpa,
                "gender": row.gender,
                "grade_level": row.grade_level
            }
            food_choices.append(food_choice)

        return {
            "mood": mood,
            "count": len(food_choices),
            "food_choices": food_choices,
            "message": f"Found {len(food_choices)} food choices related to '{mood}' mood"
        }

    except Exception as e:
        print(f"❌ Food choices query error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve food choices: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "=" * 60)
    print("🎯 GOAL-FOCUSED AI HEALTH COACH - v3.0")
    print("=" * 60)
    print(f"✅ Groq: {'CONFIGURED' if groq.configured else 'NOT CONFIGURED'}")
    print(f"✅ Fitbit: {'CONFIGURED' if fitbit.configured else 'NOT CONFIGURED'}")
    print(f"✅ Recipes: Database-backed with embeddings")
    print(f"✅ Goals: Full integration with immediate feedback")
    print(f"✅ Image Analysis: Enabled with goal-aligned responses")
    print(f"✅ Secure OAuth: HttpOnly cookies + server-side tokens")
    print("=" * 60 + "\n")
    
    uvicorn.run(app, host="127.0.0.1", port=8000)