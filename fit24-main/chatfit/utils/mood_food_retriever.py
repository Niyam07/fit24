"""
RAG-style retriever for mood-based foods.

Embeds a query using SentenceTransformer and searches MoodFood table
via pgvector cosine distance for relevant food recommendations.
"""

import logging
from typing import Optional

# Lazy-load sentence_transformers to avoid import-time issues
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SentenceTransformer = None
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logging.warning("sentence_transformers not available, mood food retrieval disabled")

from sqlalchemy.orm import Session

from db import SessionLocal
from models import MoodFood

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize shared embedder (lazy-loaded to avoid download issues on import)
_EMBEDDER = None

def _get_embedder():
    """Lazy-load the embedder model on first use"""
    global _EMBEDDER
    if _EMBEDDER is None:
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            raise RuntimeError("SentenceTransformers not available - mood food retrieval disabled")
        _EMBEDDER = SentenceTransformer("all-MiniLM-L6-v2")
    return _EMBEDDER


def get_mood_food_candidates(
    mood: str,
    context: str = "",
    limit: int = 8,
    db: Optional[Session] = None
) -> list[dict]:
    """
    Retrieve mood-based food recommendations using RAG with pgvector.

    Args:
        mood: Mood string (e.g., "happy", "stressed", "tired")
        context: Additional context for the query (e.g., "looking for quick snacks")
        limit: Maximum number of results to return (default 8)
        db: Optional SQLAlchemy session (creates new one if not provided)

    Returns:
        List of dicts with keys:
        - id: UUID string
        - title: Food name
        - description: Optional description
        - mood_tags: List of mood tags (e.g., ["happy", "comfort"])
        - tags: List of food tags (e.g., ["chocolate", "dessert"])
        - calories: Integer or None
        - macros: JSON object or None

        Returns empty list if no matches found (never raises exception).
    """
    
    # Build query string for embedding
    query_str = f"mood: {mood}"
    if context:
        query_str += f"; context: {context}"
    
    try:
        # Encode query using shared SentenceTransformer (lazy-loaded)
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            logger.warning("SentenceTransformers not available, returning empty mood food results")
            return []
            
        embedder = _get_embedder()
        query_embedding = embedder.encode(query_str, convert_to_numpy=False)
        
        logger.debug(f"Encoded query: {query_str}")
        
        # Create session if not provided
        session_local = db if db is not None else SessionLocal()
        should_close = db is None
        
        try:
            # Query MoodFood using pgvector cosine distance (<->)
            # Order by cosine distance (smallest = most similar)
            results = (
                session_local.query(MoodFood)
                .order_by(MoodFood.embedding.op("<->")(query_embedding))
                .limit(limit)
                .all()
            )
            
            logger.info(f"Retrieved {len(results)} candidates for mood '{mood}'")
            
            # Convert to list of dicts
            candidates = []
            for row in results:
                candidates.append({
                    "id": row.id,
                    "title": row.title,
                    "description": row.description,
                    "mood_tags": row.mood_tags or [],
                    "tags": row.tags or [],
                    "calories": row.calories,
                    "macros": row.macros or {}
                })
            
            return candidates
        
        finally:
            if should_close:
                session_local.close()
    
    except Exception as e:
        logger.error(f"Error retrieving mood food candidates: {str(e)}", exc_info=True)
        # Graceful degradation: return empty list instead of raising
        return []
