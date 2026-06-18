"""
Script to generate embeddings for MoodFood rows with NULL embeddings.
Reuses SentenceTransformer helper, connects to Postgres via DATABASE_URL, and updates only missing embeddings.
"""
import os
import logging
from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer
import numpy as np

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

# Load DATABASE_URL from environment
DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL:
    raise RuntimeError('DATABASE_URL environment variable not set')

# Load embedding model (reuse helper if available)
try:
    from utils.sentiment_analyzer import get_embedding_model
    model = get_embedding_model()
except ImportError:
    model = SentenceTransformer('all-MiniLM-L6-v2')

# Connect to database
engine = create_engine(DATABASE_URL)

# Query MoodFood rows with NULL embedding
SELECT_QUERY = """
SELECT id, title, mood_tags, tags, description
FROM mood_food
WHERE embedding IS NULL
"""

UPDATE_QUERY = """
UPDATE mood_food
SET embedding = :embedding
WHERE id = :id
"""

def build_embedding_text(row):
    return f"title: {row['title']}; moods: {row['mood_tags']}; tags: {row['tags']}; desc: {row['description']}"

def main(dry_run=False):
    with engine.connect() as conn:
        result = conn.execute(text(SELECT_QUERY))
        rows = result.fetchall()
        if not rows:
            logging.info('No MoodFood rows with NULL embedding found.')
            return
        updated = 0
        for row in rows:
            # Convert Row to dict
            row_dict = dict(row._mapping) if hasattr(row, '_mapping') else {'id': row[0], 'title': row[1], 'mood_tags': row[2], 'tags': row[3], 'description': row[4]}
            text_for_embedding = build_embedding_text(row_dict)
            embedding = model.encode(text_for_embedding)
            embedding = np.array(embedding, dtype=np.float32).tolist()
            if dry_run:
                logging.info(f"Would update mood_food id={row_dict['id']} with embedding.")
            else:
                conn.execute(text(UPDATE_QUERY), {'embedding': embedding, 'id': row_dict['id']})
            updated += 1
        if dry_run:
            logging.info(f"Dry run: Would update {updated} MoodFood rows with embeddings.")
        else:
            logging.info(f'Updated {updated} MoodFood rows with embeddings.')

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Generate MoodFood embeddings')
    parser.add_argument('--dry-run', action='store_true', help='Only log what would be updated, do not write to DB')
    args = parser.parse_args()
    main(dry_run=args.dry_run)
