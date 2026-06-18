#!/usr/bin/env python3
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
engine = create_engine(os.getenv('DATABASE_URL'))

with engine.connect() as conn:
    # Check tables
    result = conn.execute(text("""SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;"""))
    print('Tables in database:')
    for row in result:
        print(f'  - {row[0]}')
    
    # Check mood_food schema
    result = conn.execute(text("""SELECT column_name, data_type FROM information_schema.columns WHERE table_name='mood_food' ORDER BY ordinal_position;"""))
    print('\nmood_food columns:')
    for row in result:
        print(f'  - {row[0]}: {row[1]}')
    
    # Check indexes
    result = conn.execute(text("""SELECT indexname FROM pg_indexes WHERE tablename='mood_food';"""))
    print('\nIndexes:')
    for row in result:
        print(f'  - {row[0]}')
