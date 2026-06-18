from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

pw = 'NewStrongPass123!'
enc = quote_plus(pw)

url = f'postgresql://postgres:{enc}@localhost:5432/health_coach'
print('Testing:', url.replace(enc, '*****'))

try:
    engine = create_engine(url)
    with engine.connect() as conn:
        print('? direct DB test OK:', conn.execute(text('SELECT 1')).scalar())
except Exception as e:
    print('? direct DB test FAILED:', e)
