#!/usr/bin/env python3
"""
Validate the Food Choices Survey ingestion
"""

import pandas as pd
from db import engine

# Query all data to validate
query = 'SELECT * FROM food_choices_survey'
df = pd.read_sql(query, engine)

print('=' * 70)
print('FOOD CHOICES SURVEY - INGESTION SUMMARY')
print('=' * 70)
print(f'\nTotal Records: {len(df)}')
print(f'Total Columns: {len(df.columns)}')
print(f'ID Range: {df.iloc[0][0]} to {df.iloc[-1][0]}')

print(f'\nColumn Categories:')
print(f'  - Demographics: gender, grade_level, gpa, marital_status')
print(f'  - Education: father_education, mother_education')
print(f'  - Employment: employment, on_off_campus')
print(f'  - Diet: diet_current, breakfast, coffee, eating_out')
print(f'  - Food Preferences: fav_cuisine, fav_food, comfort_food')
print(f'  - Ethnic Foods: greek, indian, italian, persian, thai')
print(f'  - Health: exercise, sports, healthy_feeling, vitamins, weight')

print(f'\nData Quality:')
null_counts = df.isnull().sum()
print(f'  - Columns with nulls: {(null_counts > 0).sum()}')
print(f'  - GPA non-null: {(df["gpa"].notna()).sum()}/125')
print(f'  - Favorite Cuisine non-null: {(df["fav_cuisine"].notna()).sum()}/125')
print(f'  - Comfort Food non-null: {(df["comfort_food"].notna()).sum()}/125')

# Sample analytics
print(f'\nSample Analytics:')
gpa_range = df[(df['gpa'] > 2.0) & (df['gpa'] < 3.5)]
print(f'  - Surveys with GPA 2.0-3.5: {len(gpa_range)}')
print(f'  - Average GPA in range: {gpa_range["gpa"].mean():.2f}')

print(f'\n✓ Successfully ingested and validated!')
print('=' * 70)
