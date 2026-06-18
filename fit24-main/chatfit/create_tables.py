from db import engine
from models import Base
print('Creating tables from models...')
Base.metadata.create_all(bind=engine)
print('? Tables created (if they did not already exist)')
