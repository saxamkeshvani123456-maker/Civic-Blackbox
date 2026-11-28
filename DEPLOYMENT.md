# CIVIC BLACK BOX — PRODUCTION DEPLOYMENT & OPERATION GUIDE

## 1. System Overview

Civic Black Box is an autonomous civic incident forensic investigation platform. It cross-examines physical sensor telemetry (weather reanalysis, river streamflow), mapped civil infrastructure (culverts, bridges, roads), public news coverage, and archived municipal web portals with cryptographic source provenance.

---

## 2. Infrastructure Prerequisites

| Component | Minimum Version | Production Recommendation | Purpose |
|---|---|---|---|
| **Python** | 3.11+ | Python 3.12 (virtualenv) | FastAPI backend execution engine |
| **Node.js** | 18.18+ / 20+ | Node.js 20 LTS | Next.js 16.4 SSR & static frontend |
| **MongoDB** | 6.0+ / 7.0 | MongoDB Community / Atlas ReplicaSet | Evidence cache, raw records, investigation state, and knowledge graphs |
| **Qdrant** | 1.8+ | Persistent local disk or Qdrant Cloud | 768-dimensional vector index for evidence embeddings |

---

## 3. Environment Configuration

### Backend Configuration (`backend/.env`)
Copy `backend/.env.example` to `backend/.env`:

```bash
# Application Environment
ENVIRONMENT=production
APP_NAME="Civic Black Box API"
APP_VERSION="1.0.0"
DEBUG=false
PORT=8000
HOST=0.0.0.0

# CORS Allowed Origins
CORS_ORIGINS="https://your-domain.com,http://localhost:3000,http://127.0.0.1:3000"

# MongoDB Database Connection
MONGODB_URI="mongodb://localhost:27017"
MONGODB_DATABASE_NAME="civic_black_box"

# Persistent Qdrant Storage (Local disk mode - no Docker container required)
QDRANT_URL="local"
QDRANT_STORAGE_PATH="data/qdrant"
QDRANT_COLLECTION_NAME="civic_evidence_vectors"
QDRANT_VECTOR_DIMENSION=768

# Google Gemini API (Required for semantic vector search and LLM synthesis)
# Leave empty for empirical-only mode (all connectors, graphs, and reports remain 100% operational)
GEMINI_API_KEY=""
GEMINI_REASONING_MODEL="gemini-3.8-flash"
GEMINI_EMBEDDING_MODEL="gemini-embedding-2"
```

### Frontend Configuration (`frontend/.env.local`)
Copy `frontend/.env.example` to `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL="http://localhost:8000"
NEXT_PUBLIC_APP_ENV="production"
```

---

## 4. Production Startup Instructions

### Step 1: Start MongoDB
Ensure MongoDB is running locally or connect via connection URI:
```bash
# Windows
net start MongoDB

# Linux (systemd)
sudo systemctl start mongod
```

### Step 2: Start Backend Server
```bash
cd backend

# Activate virtual environment
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies (if needed)
pip install -r requirements.txt

# Start production ASGI server with multi-worker support
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Verify backend health:
```bash
curl http://127.0.0.1:8000/api/v1/health
```

### Step 3: Build & Start Frontend Server
```bash
cd frontend

# Install production dependencies
npm ci

# Create optimized production build
npm run build

# Start Next.js production server on port 3000
npm run start -- -p 3000
```

Access the UI at `http://localhost:3000`.

---

## 5. Local-Only Dependencies & Persistent Data Paths

1. **MongoDB Collections**:
   - `evidence_cache`: 90-day SHA-256 keyed cache preventing redundant upstream API calls.
   - `evidence_records`: Permanent cryptographic record store for all ingested evidence documents.
   - `investigations`: Full investigation state, execution steps, and 9-section report dossiers.
   - `investigation_graphs`: NetworkX MultiDiGraph node/edge topology and cluster metrics.
2. **Persistent Qdrant Storage**:
   - Stored on disk at `backend/data/qdrant/`.
   - Vectors, metadata payloads, and HNSW indexes persist across server restarts.
   - Non-destructive startup preserves existing vector collections.

---

## 6. Known External Boundaries & Limitations

1. **Google Gemini Embedding 2 Key**:
   - When `GEMINI_API_KEY` is not configured, the platform operates in empirical non-RAG mode.
   - All 5 empirical data connectors, claims analysis, quote grounding, NetworkX knowledge graph, timeline, and report generation function with 100% capability.
   - Zero synthetic vectors are fabricated.
2. **GDELT DOC 2.0 API Calendar Boundary**:
   - Upstream GDELT API only supports a rolling 3-month calendar search window. Queries with historical dates older than 3 months receive recent retrospective coverage with an explicit `(Retrieved)` crawler timestamp tag.
3. **OpenStreetMap Overpass Mirrors**:
   - Public Overpass instances may rate-limit high-frequency queries. The connector enforces a 6.0-second delay between live requests and falls back to unexpired cached geographic bounds.
4. **Wayback Machine Crawl Lag**:
   - The Internet Archive CDX server indexes captures with a lag ranging from days to months. Real-time municipal events may have limited instant captures.

---

## 7. Strict Epistemic & Legal Disclaimers

> **EPISTEMIC BOUNDARY & NON-ATTRIBUTION PRINCIPLE**:
> Graph connectivity, degree centrality, and clustering metrics reflect documentation topology and must never be interpreted as legal culpability, criminal guilt, or administrative negligence. Civic Black Box is a factual data aggregation and corroboration instrument; findings represent empirical documentation availability, not legal determinations.
