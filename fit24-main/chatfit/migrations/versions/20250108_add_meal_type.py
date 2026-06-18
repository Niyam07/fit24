"""Add meal_type column to meal_log table

Revision ID: 20250108_add_meal_type
Revises: 20251204_add_food_choices_survey
Create Date: 2025-01-08 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20250108_add_meal_type'
down_revision = '20251204_add_food_choices_survey'
branch_labels = None
depends_on = None


def upgrade():
    # Add meal_type column to meal_log table
    op.add_column('meal_log', sa.Column('meal_type', sa.Text(), nullable=True))


def downgrade():
    # Remove meal_type column from meal_log table
    op.drop_column('meal_log', 'meal_type')