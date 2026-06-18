from fastapi import APIRouter
from sqlalchemy import create_engine, text
import os

router = APIRouter()

DATABASE_URL = os.getenv('DATABASE_URL')
engine = create_engine(DATABASE_URL)

@router.get('/debug/mood-food/embeddings-status')
def embeddings_status():
    """Returns count of mood_food rows with/without embeddings."""
    with engine.connect() as conn:
        total = conn.execute(text('SELECT COUNT(*) FROM mood_food')).scalar()
        with_emb = conn.execute(text('SELECT COUNT(*) FROM mood_food WHERE embedding IS NOT NULL')).scalar()
        without_emb = total - with_emb
    return {
        'total': total,
        'with_embedding': with_emb,
        'without_embedding': without_emb
    }
