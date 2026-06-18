import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy_utils import database_exists, create_database

load_dotenv()

DATABASE_URL =  "postgresql://postgres:postgres@localhost:5432/health_coach"


print("\n" + "=" * 60)
print("🗄️  DATABASE SETUP")
print("=" * 60)

# Mask password for display
display_url = DATABASE_URL.replace(':postgres@', ':***@')
print(f"Connecting to: {display_url}\n")

try:
    engine = create_engine(DATABASE_URL)
    
    # Create database
    if not database_exists(engine.url):
        print("📦 Creating database...")
        create_database(engine.url)
        print("✅ Created database: health_coach")
    else:
        print("✅ Database already exists: health_coach")
    
    # Enable pgvector extension - with better error handling
    print("\n🔌 Setting up pgvector extension...")
    try:
        with engine.connect() as conn:
            # Check if extension exists first
            result = conn.execute(text(
                "SELECT COUNT(*) FROM pg_extension WHERE extname = 'vector';"
            ))
            count = result.scalar()
            
            if count == 0:
                conn.execute(text("CREATE EXTENSION vector;"))
                conn.commit()
                print("✅ Created vector extension")
            else:
                print("✅ Vector extension already exists")
                
    except Exception as e:
        print(f"⚠️  Vector extension setup issue: {e}")
        # Try to check if it's already there anyway
        try:
            with engine.connect() as conn:
                result = conn.execute(text(
                    "SELECT COUNT(*) FROM pg_extension WHERE extname = 'vector';"
                ))
                if result.scalar() > 0:
                    print("✅ Vector extension is actually available, continuing...")
                else:
                    raise Exception("Vector extension not available")
        except:
            print("\n❗ CRITICAL: Vector extension is not available!")
            raise
    
    # Create tables
    print("\n📋 Creating tables...")
    from models import Base
    Base.metadata.create_all(bind=engine)
    print("✅ Tables created: User, UserGoal, MealLog, Recipe")
    
    # Verify tables exist
    print("\n🔍 Verifying tables...")
    with engine.connect() as conn:
        result = conn.execute(text(
            """
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name;
            """
        ))
        tables = [row[0] for row in result]
        print(f"✅ Found tables: {', '.join(tables)}")
    
    print("\n" + "=" * 60)
    print("🎉 Database setup complete!")
    print("=" * 60 + "\n")

except Exception as e:
    print(f"\n❌ Setup failed: {e}")
    print("\nTroubleshooting:")
    print("  1. Check container: docker ps")
    print("  2. Check logs: docker logs health_coach_db")
    print("  3. Verify extension manually:")
    print("     docker exec -it health_coach_db psql -U postgres -d health_coach -c \"SELECT * FROM pg_extension WHERE extname='vector';\"")
    exit(1)