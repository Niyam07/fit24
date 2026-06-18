"""Add FoodChoicesSurvey table for Kaggle dataset

Revision ID: 20251204_add_food_choices_survey
Revises: 20251204_add_moodfood
Create Date: 2025-12-04 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20251204_add_food_choices_survey'
down_revision = '20251204_add_moodfood'
branch_labels = None
depends_on = None


def upgrade():
    # Create the food_choices_survey table
    op.create_table(
        'food_choices_survey',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        
        # Demographics
        sa.Column('gender', sa.Integer()),
        sa.Column('grade_level', sa.Integer()),
        sa.Column('gpa', sa.Float()),
        sa.Column('marital_status', sa.Float()),
        
        # Education
        sa.Column('father_education', sa.Float()),
        sa.Column('mother_education', sa.Float()),
        
        # Profession/Employment
        sa.Column('father_profession', sa.Text()),
        sa.Column('mother_profession', sa.Text()),
        sa.Column('employment', sa.Float()),
        
        # Location
        sa.Column('on_off_campus', sa.Float()),
        
        # Diet current
        sa.Column('diet_current', sa.Text()),
        sa.Column('diet_current_coded', sa.Integer()),
        
        # Eating habits & behaviors
        sa.Column('breakfast', sa.Integer()),
        sa.Column('coffee', sa.Integer()),
        sa.Column('cook', sa.Float()),
        sa.Column('eating_changes', sa.Text()),
        sa.Column('eating_changes_coded', sa.Integer()),
        sa.Column('eating_changes_coded1', sa.Integer()),
        sa.Column('eating_out', sa.Integer()),
        sa.Column('exercise', sa.Float()),
        
        # Comfort food
        sa.Column('comfort_food', sa.Text()),
        sa.Column('comfort_food_reasons', sa.Text()),
        sa.Column('comfort_food_reasons_coded', sa.Float()),
        sa.Column('comfort_food_reasons_coded_1', sa.Integer()),
        
        # Food preferences
        sa.Column('cuisine', sa.Float()),
        sa.Column('fav_cuisine', sa.Text()),
        sa.Column('fav_cuisine_coded', sa.Integer()),
        sa.Column('fav_food', sa.Float()),
        sa.Column('food_childhood', sa.Text()),
        sa.Column('healthy_meal', sa.Text()),
        sa.Column('ideal_diet', sa.Text()),
        sa.Column('ideal_diet_coded', sa.Integer()),
        sa.Column('meals_dinner_friend', sa.Text()),
        
        # Ethnic food preferences
        sa.Column('ethnic_food', sa.Integer()),
        sa.Column('greek_food', sa.Integer()),
        sa.Column('indian_food', sa.Integer()),
        sa.Column('italian_food', sa.Integer()),
        sa.Column('persian_food', sa.Float()),
        sa.Column('thai_food', sa.Integer()),
        
        # Calorie estimates
        sa.Column('calories_chicken', sa.Integer()),
        sa.Column('calories_day', sa.Float()),
        sa.Column('calories_scone', sa.Float()),
        sa.Column('tortilla_calories', sa.Float()),
        sa.Column('turkey_calories', sa.Integer()),
        sa.Column('waffle_calories', sa.Integer()),
        
        # Daily intake items
        sa.Column('drink', sa.Float()),
        sa.Column('fries', sa.Integer()),
        sa.Column('fruit_day', sa.Integer()),
        sa.Column('soup', sa.Float()),
        sa.Column('veggies_day', sa.Integer()),
        
        # Health & lifestyle
        sa.Column('healthy_feeling', sa.Integer()),
        sa.Column('income', sa.Float()),
        sa.Column('life_rewarding', sa.Float()),
        sa.Column('nutritional_check', sa.Integer()),
        sa.Column('parents_cook', sa.Integer()),
        sa.Column('pay_meal_out', sa.Integer()),
        sa.Column('self_perception_weight', sa.Float()),
        sa.Column('sports', sa.Float()),
        sa.Column('type_sports', sa.Text()),
        sa.Column('vitamins', sa.Integer()),
        sa.Column('weight', sa.Text()),
        
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('food_choices_survey')
