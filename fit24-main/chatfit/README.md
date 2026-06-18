# 🤖 fit24 - AI Health Coach

> Your personal AI-powered health companion that tracks fitness, analyzes meals, monitors mood, and provides personalized health insights using Claude AI, Google Gemini, Fitbit integration, and Pinecone vector storage.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)
![React](https://img.shields.io/badge/React-18-blue.svg)
![TypeScript](https://img.shields.io/badge/TypeScript-5.2-blue.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

---

## ✨ Features

### 🎯 Core Capabilities
- **💬 Conversational AI Health Coach** - Natural language interaction powered by Claude & Gemini
- **📸 Food Image Analysis** - Upload meal photos for automatic nutrition estimation
- **⌚ Fitbit Integration** - Auto-sync steps, sleep, and heart rate data
- **😊 Mood Detection** - AI-powered sentiment analysis from your messages
- **📊 Progress Tracking** - Track your health journey over time
- **🧠 Intelligent Memory** - Stores conversation history using Pinecone vector database
- **🔥 Calorie-Focused Feedback** - Detailed calorie analysis and metabolic insights

### 🎨 Modern UI (React Frontend)
- Clean, modern design with dark mode
- Responsive metrics dashboard
- Real-time data syncing
- Smooth animations and transitions
- Mobile-friendly layout
- Built with React, TypeScript, TailwindCSS

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+** - Backend
- **Node.js 16+** - Frontend
- **Fitbit Developer Account** - For fitness tracking
- **Claude API Key** - Primary AI (Anthropic)
- **Google AI Studio API Key** - For Gemini
- **Pinecone Account** - For vector storage

### 1. Clone the Repository
```bash
git clone <your-repo-url>
cd fit24/chatfit
```

### 2. Database Setup (PostgreSQL + pgvector)

#### Start PostgreSQL with Docker
```bash
docker compose up -d db
```

This starts a PostgreSQL 16 container with pgvector extension pre-installed. The database will:
- Run on `localhost:5432`
- Create a database named `health_coach` (or as specified in `.env`)
- Automatically initialize the vector extension
- Store data in a named volume for persistence

**Example `DATABASE_URL` in `.env`:**
```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=NewStrongPass123!
POSTGRES_DB=health_coach
DATABASE_URL=postgresql://postgres:NewStrongPass123!@localhost:5432/health_coach
```

**To stop the database:**
```bash
docker compose down
```

#### Seed MoodFood Table (Optional)
Once the database is running, you can populate the MoodFood table with mood-based food recommendations:

```bash
docker compose up -d db
python scripts/ingest_mood_food.py
```

This ingests food items from `data/mood_food_seed.csv` into the database, mapping foods to moods (happy, sad, stressed, angry, bored, anxious) with nutritional data. The script is idempotent—running it multiple times will update existing records.

#### Food Choices Dataset
To load the Kaggle Food Choices survey dataset for analytics and RAG:

```bash
# Run the database migration
alembic upgrade head

# Ingest the food choices data
python scripts/ingest_food_choices.py
```

This populates the `food_choices_survey` table with 125 survey responses containing food preferences, eating habits, demographics, and health information. The ingestion script:
- Reads `data/food_choices.csv` (Kaggle Food Choices Dataset)
- Maps 61 CSV columns to database fields
- Uses the Docker PostgreSQL instance on `localhost:5433` (via `DATABASE_URL` env var)
- Truncates and reloads the table on each run (idempotent)
- Logs detailed ingestion statistics

The dataset is useful for:
- Analyzing food preferences and eating patterns
- RAG queries for health coaching context
- Understanding demographic correlations with diet
- Building recommendation systems

### 3. Backend Setup

#### Install Python Dependencies
```bash
pip install -r requirements.txt
```

#### Configure Environment Variables
Create a `.env` file in the root directory (if not already present):

```env
# AI APIs
ANTHROPIC_API_KEY=your_claude_api_key
GOOGLE_API_KEY=your_gemini_api_key

# Fitbit OAuth
FITBIT_CLIENT_ID=your_fitbit_client_id
FITBIT_CLIENT_SECRET=your_fitbit_client_secret
FITBIT_REDIRECT_URI=http://localhost:8000/fitbit/callback

# Pinecone
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=your_pinecone_environment
PINECONE_INDEX_NAME=ai-health-coach-768

# Frontend
FRONTEND_BASE_URL=http://localhost:3000

# Server
API_URL=http://localhost:8000
```

### 3. Frontend Setup

#### Navigate to Frontend Directory
```bash
cd frontend
```

#### Install Node Dependencies
```bash
npm install
```

### 4. Run the Application

#### Terminal 1 - Start Backend (FastAPI)
```bash
cd chatfit
python server.py
```
Backend will run at `http://localhost:8000`

#### Terminal 2 - Start Frontend (React)
```bash
cd chatfit/frontend
npm run dev
```
Frontend will run at `http://localhost:3000`

#### Open Your Browser
Navigate to `http://localhost:3000`

---

## 📁 Project Structure

```
chatfit/
├── server.py              # FastAPI backend (port 8000)
├── .env                   # Environment variables (create this)
├── requirements.txt       # Python dependencies
├── utils/                 # Backend helper modules
│   ├── conversation.py    # AI conversation orchestrator
│   ├── fitbit_helper.py   # Fitbit API integration
│   └── gemini_helper.py   # Gemini AI helper
├── frontend/              # React frontend (port 3000)
│   ├── src/
│   │   ├── App.tsx        # Main app component
│   │   ├── components/    # UI components
│   │   ├── services/      # API services
│   │   └── types/         # TypeScript types
│   ├── package.json
│   └── vite.config.ts
└── README.md
```

---

## 🔧 Technology Stack

### Backend
- **FastAPI** - Modern Python web framework
- **Claude (Anthropic)** - Primary conversational AI
- **Google Gemini** - Fallback AI and vision capabilities
- **Pinecone** - Vector database for conversation history
- **Fitbit API** - Health and fitness data integration

### Frontend
- **React 18** - UI library
- **TypeScript** - Type safety
- **Vite** - Build tool and dev server
- **TailwindCSS** - Utility-first CSS
- **Axios** - HTTP client
- **Lucide React** - Icon library
- **Recharts** - Data visualization
- **date-fns** - Date formatting

---

## 🔌 API Endpoints

### Health & Debug
- `GET /` - Health check
- `GET /debug` - Debug information

### Fitbit Integration
- `GET /fitbit/auth` - Get Fitbit authorization URL
- `GET/POST /fitbit/callback` - OAuth callback handler
- `POST /fitbit/data` - Sync Fitbit data
- `GET /fitbit/latest` - Get latest cached data

### AI Chat
- `POST /chat` - Send message to AI coach

### Image Analysis
- `POST /analyze-image` - Analyze food image

---

## 🔐 Security Notes

- Never commit `.env` file to version control
- Store API keys securely
- Use environment variables for all sensitive data
- Fitbit tokens are stored in-memory (consider database for production)

---

## 🐛 Troubleshooting

### Backend won't start
```bash
# Check if port 8000 is in use
netstat -ano | findstr :8000

# Verify environment variables
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print(os.getenv('ANTHROPIC_API_KEY'))"
```

### Frontend won't start
```bash
# Check if port 3000 is in use
netstat -ano | findstr :3000

# Reinstall dependencies
cd frontend
rm -rf node_modules package-lock.json
npm install
```

### Fitbit connection fails
- Verify `FITBIT_REDIRECT_URI` matches your Fitbit app settings
- Check that backend is running on port 8000
- Ensure `FRONTEND_BASE_URL` is correct

---

## 📊 Data Storage

### Backend (In-Memory)
- Fitbit tokens (temporary, per session)
- Latest sync data cache

### Pinecone (Persistent)
- Conversation history
- User context and embeddings
- Health insights over time

### Frontend (localStorage)
- Fitbit connection state
- Fitbit tokens
- Dark mode preference

---

## 🤝 Contributing

This is a personal project. Feel free to fork and customize for your needs!

---

## 📄 License

MIT License - feel free to use and modify as needed.

---

## 🙏 Acknowledgments

- **Anthropic** - Claude AI
- **Google** - Gemini AI and vision capabilities
- **Fitbit** - Fitness data and health metrics
- **Pinecone** - Vector database infrastructure

---

## 📧 Support

For issues or questions, please open an issue on GitHub.

---

**Built with ❤️ for better health tracking**
