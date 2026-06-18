-- init_db.sql
-- Creates pgvector extension & tables. This runs once on DB init (docker-compose startup).

-- Ensure pgcrypto is available for gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- Users table
CREATE TABLE IF NOT EXISTS app_user (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT UNIQUE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- Goals table
CREATE TABLE IF NOT EXISTS user_goal (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  height_cm REAL,
  weight_kg REAL,
  target_weight_kg REAL,
  bmi REAL,
  notes TEXT,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- Meals / meal logs
CREATE TABLE IF NOT EXISTS meal_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  meal_type TEXT, -- breakfast/lunch/dinner/snacks
  description TEXT,
  metadata JSONB,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- Recipes table (embeddings stored using pgvector)
-- using dimension 384 (all-MiniLM-L6-v2). If you change embedding model, change dim.
CREATE TABLE IF NOT EXISTS recipe (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT,
  ingredients TEXT,
  instructions TEXT,
  source TEXT,
  embedding vector(384)
);

-- Index for fast nearest-neighbour search. For large datasets create AFTER bulk-insert if needed.
CREATE INDEX IF NOT EXISTS recipe_embedding_idx ON recipe USING ivfflat (embedding vector_l2_ops) WITH (lists = 100);
 
-- Mood-based foods table (embeddings stored using pgvector)
CREATE TABLE IF NOT EXISTS mood_food (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT NOT NULL,
  description TEXT,
  mood_tags TEXT[],
  tags TEXT[],
  calories INTEGER,
  macros JSONB,
  embedding vector(384)
);

CREATE INDEX IF NOT EXISTS mood_food_embedding_idx ON mood_food USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
