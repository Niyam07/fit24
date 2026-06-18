"""Add MoodFood table with pgvector embedding and ivfflat index

Revision ID: 20251204_add_moodfood
Revises: 
Create Date: 2025-12-04 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20251204_add_moodfood'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Ensure required extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS pgcrypto;')
    op.execute('CREATE EXTENSION IF NOT EXISTS vector;')

    # Create table (embedding added separately to use the vector type)
    op.create_table(
        'mood_food',
        sa.Column('id', sa.dialects.postgresql.UUID(as_uuid=False), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('mood_tags', sa.ARRAY(sa.Text())),
        sa.Column('tags', sa.ARRAY(sa.Text())),
        sa.Column('calories', sa.Integer()),
        sa.Column('macros', sa.JSON()),
    )

    # Add pgvector embedding column with the same dimension used elsewhere (384)
    op.execute('ALTER TABLE mood_food ADD COLUMN embedding vector(384);')

    # Create ivfflat index using cosine operator for similarity search
    # Use a moderate 'lists' parameter; tune for your dataset size (e.g., 100)
    op.execute(
        "CREATE INDEX IF NOT EXISTS mood_food_embedding_idx ON mood_food USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);"
    )


def downgrade():
    # Drop index and table
    op.execute('DROP INDEX IF EXISTS mood_food_embedding_idx;')
    op.drop_table('mood_food')
