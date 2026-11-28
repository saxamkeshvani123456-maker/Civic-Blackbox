# CIVIC BLACK BOX
> **Autonomous AI Civic Investigation Engine**

Civic Black Box investigates real-world civic incidents (flooding, infrastructure collapses, drainage failures, project delays, and public service disputes) using genuine public datasets, official records, verified sensor APIs, and accredited news archives.

Every finding is attributed to verifiable sources, distinguishing verified facts, official statements, allegations, conflicting evidence, and unlocated records (`NOT_FOUND_IN_SEARCHED_SOURCES`).

---

## 🏛️ Project Structure

```
CivicBlackBox/
├── backend/                  # FastAPI 0.115+ (Async Python)
│   ├── app/
│   │   ├── api/v1/           # API endpoints (health, investigations)
│   │   ├── core/             # Configuration & environment variables
│   │   ├── db/               # Async MongoDB & Async Qdrant clients
│   │   ├── schemas/          # Abstract Pydantic v2 data models
│   │   └── main.py           # FastAPI application factory
│   ├── requirements.txt      # Locked, tested backend dependencies
│   └── .env.example          # Backend environment template
├── frontend/                 # Next.js 16 (App Router + React 19 + Tailwind CSS)
│   ├── src/
│   │   ├── app/              # Next.js App Router (Dashboard shell)
│   │   ├── components/       # UI Components
│   │   └── lib/              # API clients & configuration
│   ├── package.json
│   ├── tailwind.config.ts
│   └── .env.example          # Frontend environment template
├── docs/                     # Architectural & Engineering Specifications
│   ├── ARCHITECTURE.md       # Full system architecture
│   ├── ENVIRONMENT_SETUP.md  # Step-by-step setup guide
│   └── API_INTEGRATION_CHECKLIST.md # Verified external data sources
└── README.md
```

---

## 🚀 Quick Start (Phase 1)

### 1. Prerequisites
- Python 3.11+
- Node.js 20+ (Node v24 recommended)
- MongoDB 7.0+ (running locally or remote connection URI)
- Qdrant 1.12+ (running locally at `http://localhost:6333` or in-memory)

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
Backend Health Check: `http://localhost:8000/api/v1/health`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Frontend Dashboard: `http://localhost:3000`

---

## 🛡️ Hackathon Verification & Integrity Rules
1. **Zero Dummy Data:** The platform contains no mock incidents, invented rainfall numbers, or fake government files.
2. **Attribution Guarantee:** Claims cite real documents and sensor records with token/semantic overlap validation.
3. **Epistemic Honesty:** Official statements are classified as attributed claims, never as automatic proof of physical occurrences.
4. **Transparent Unknowns:** Unlocated public documents are explicitly recorded as `NOT_FOUND_IN_SEARCHED_SOURCES`.
