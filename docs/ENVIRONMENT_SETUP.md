# Environment Setup Guide

## Prerequisites
- **Python:** Version 3.11 or later (Tested on Python 3.14)
- **Node.js:** Version 20 or later (Tested on Node v24)
- **MongoDB:** Version 7.0+ (Running on `localhost:27017` or MongoDB Atlas URI)
- **Qdrant:** Version 1.12+ (Running on `localhost:6333` or in-memory fallback for local dev)

---

## 1. Backend Environment Setup

1. Open a terminal in `CivicBlackBox/backend`:
   ```bash
   cd backend
   python -m venv .venv
   ```
2. Activate the virtual environment:
   - **Windows:**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     source .venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` to configure your MongoDB URI, Qdrant URL, and Google GenAI API Key.
5. Start the backend development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
6. Verify health endpoint:
   Open `http://localhost:8000/api/v1/health` in your browser.

---

## 2. Frontend Environment Setup

1. Open a terminal in `CivicBlackBox/frontend`:
   ```bash
   cd frontend
   npm install
   ```
2. Configure frontend environment variables:
   ```bash
   cp .env.example .env.local
   ```
   Ensure `NEXT_PUBLIC_API_URL=http://localhost:8000` is set.
3. Start the Next.js development server:
   ```bash
   npm run dev
   ```
4. Access the dashboard:
   Open `http://localhost:3000` in your browser.

---

## 3. Running Services via Docker (Optional)

If you prefer running MongoDB and Qdrant in local containers:
```bash
# Start MongoDB 7
docker run -d --name civic-mongo -p 27017:27017 -v mongo_data:/data/db mongo:7.0

# Start Qdrant
docker run -d --name civic-qdrant -p 6333:6333 -p 6334:6334 -v qdrant_data:/qdrant/storage qdrant/qdrant:v1.12.1
```
