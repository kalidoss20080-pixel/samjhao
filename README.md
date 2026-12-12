# SAMJHAO – Understand the Notice. Know What to Do.

**Team:** CODE PIRATES (Chennai Institute of Technology)  
**Event:** Code Relay 5.0 • **Domain:** Governance & Public Services • **Track:** Web2 – AI for Bharat

SAMJHAO converts complicated government notices, pension payment holds, scholarship rejections, and official SMS updates into simple, verified, actionable guidance in **Tamil, Hindi, Odia, and English**, backed by **OpenCV + EasyOCR**, **Official Government Rule RAG**, **Privacy-First PII Masking**, and **Human-in-the-Loop Verification**.

---

## Project Folder Structure

```text
samjhao/
├── .env.example
├── docker-compose.yml
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, lifespan seeding, Swagger /docs
│   │   ├── config.py                # Env-driven configuration
│   │   ├── database.py              # SQLAlchemy engine (PostgreSQL / SQLite fallback)
│   │   ├── models.py                # ORM models (Cases, Actions, Replies, Timeline, SMS, Audit)
│   │   ├── schemas.py               # Pydantic validation schemas
│   │   ├── security.py              # PBKDF2 auth, PyJWT, RBAC, Aadhaar/Bank/PAN/Phone masking
│   │   ├── data/
│   │   │   └── verified_gov_rules.json  # Curated, dated official government circulars & URLs
│   │   ├── routers/
│   │   │   ├── auth.py              # Login, citizen registration, /me
│   │   │   ├── cases.py             # Upload, text/SMS, tracking, PDF reply, Demo submission, deletion
│   │   │   ├── helper.py            # Protected Helper Dashboard + offline idempotent sync
│   │   │   ├── voice.py             # Multilingual Voice Q&A assistant
│   │   │   ├── analytics.py         # Real SQL-backed operational metrics
│   │   │   ├── admin.py             # Retention policy, purge, audit logs, RAG governance
│   │   │   └── samples.py           # Synthetic demo notices & generated PNG sample
│   │   └── services/
│   │       ├── ocr_service.py       # OpenCV preprocessing + EasyOCR / PyPDF (+ Tesseract fallback)
│   │       ├── rag_service.py       # Vector search (FAISS / NumPy cosine) + source freshness check
│   │       ├── notice_analyzer.py   # 11-step classification, entity/deadline extraction, escalation
│   │       ├── explanation_service.py # 7-section TA/HI/OR/EN explanations, Action Plan, Reply, Voice Q&A
│   │       ├── pdf_service.py       # ReportLab downloadable formal reply PDF
│   │       ├── sms_service.py       # Configurable Twilio / clearly labeled SMS Simulator
│   │       ├── case_pipeline.py     # Case lifecycle, 7-day retention purge, serialization
│   │       └── seed_service.py      # Demo users, synthetic PNG generator, initial seed cases
│   └── tests/
│       └── test_samjhao.py          # Unit & end-to-end integration tests
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── index.html
    ├── tailwind.config.js
    └── src/
        ├── App.tsx
        ├── types.ts
        ├── api/client.ts
        ├── context/AuthContext.tsx
        ├── components/
        │   ├── Navbar.tsx
        │   ├── StatusBadge.tsx
        │   └── VoiceAssistant.tsx
        └── pages/
            ├── LandingPage.tsx
            ├── CitizenDashboardPage.tsx
            ├── UploadNoticePage.tsx       # Upload/Camera/SMS/Manual + Consent + Processing steps
            ├── NoticeAnalysisPage.tsx     # 7 sections, TTS, Why SAMJHAO Says This, Confidence
            ├── ActionPlanPage.tsx
            ├── ReplyGenerationPage.tsx    # Editable reply + PDF + DEMO MODE portal submission
            ├── CaseTrackingPage.tsx       # 7-stage status bar + timeline + SMS simulator log
            ├── LoginPage.tsx
            ├── HelperDashboardPage.tsx    # Escalation review + Offline queue & idempotent sync
            ├── AnalyticsPage.tsx
            └── AdminPage.tsx              # 7-day retention config, purge, RAG sources, audit log
```

---

## Setup & Installation

### 1. Environment Variables
Copy `.env.example` to `.env` and adjust as needed:
- `DATABASE_URL`: Defaults to SQLite (`sqlite:///./samjhao.db`) for zero-config local execution, or set `postgresql+psycopg2://samjhao:samjhao_dev_password@localhost:5432/samjhao` for PostgreSQL.
- `FILE_RETENTION_DAYS`: Defaults to `7`.
- `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`: Optional external LLM; when unset, SAMJHAO runs its deterministic Local Rule-Grounded Reasoning Engine.
- `SMS_PROVIDER`, `TWILIO_*`: Optional Twilio SMS; when unset, SAMJHAO runs its clearly labeled `[SIMULATED SMS]` log.

### 2. Backend Setup (Python 3.12+)
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- API Docs (Swagger): `http://127.0.0.1:8000/docs`

### 3. Frontend Setup (React + TypeScript + Vite + Tailwind)
```powershell
cd frontend
npm install
npm run dev
```
- Citizen & Helper Web App: `http://localhost:5173`

### 4. Docker Compose (PostgreSQL 16 + Backend + Frontend)
```bash
docker compose up --build
```

---

## Demo Accounts (Local Development Only)
When `ENABLE_DEMO_SEED=true` (local dev default):
- **Citizen:** `citizen` / `Citizen@123`
- **Verified Helper:** `helper` / `Helper@123`
- **Admin:** `admin` / `Admin@123`

In production (`APP_ENV=production`), `ENABLE_DEMO_SEED` defaults to `false` and no public demo credentials are seeded or shown in the login UI. Set `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD`, and `INITIAL_ADMIN_EMAIL` securely in Render to bootstrap your production admin user.

---

## Production Deployment (GitHub + Vercel + Render + Managed PostgreSQL + S3/R2)

### 1. Database Migrations (Alembic)
```powershell
cd backend
alembic upgrade head
```

### 2. Backend on Render
- Connect your GitHub repository to **Render** -> **New Web Service** (or use `render.yaml` Blueprint).
- **Runtime:** `Docker` | **Root Directory:** `backend` | **Dockerfile Path:** `./Dockerfile`
- **Health Check Path:** `/api/health`
- **Start Command:** Handled automatically by `backend/Dockerfile` (`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`).
- **Render Managed PostgreSQL:** Create a Render PostgreSQL database and link its connection string to `DATABASE_URL`.
- **Persistent Storage (S3/R2):** Configure `CLOUD_STORAGE_PROVIDER=s3` with `S3_BUCKET_NAME`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_REGION` (e.g., Cloudflare R2 free tier or AWS S3).
- **Required Render Env Vars:** `APP_ENV=production`, `SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`, `ENABLE_DEMO_SEED=false`, `OCR_ENGINE=tesseract`, `FILE_RETENTION_DAYS=7`.

### 3. Frontend on Vercel
- Import the GitHub repository in **Vercel** (`frontend/vercel.json` handles SPA route rewrites).
- **Root Directory:** `frontend` | **Framework Preset:** `Vite` | **Build Command:** `npm run build` | **Output Directory:** `dist`.
- **Required Vercel Env Vars:** `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`, `VITE_ENABLE_DEMO_LOGIN=false`.

## Running Tests
```powershell
cd backend
python -m pytest tests/test_samjhao.py -v
```

