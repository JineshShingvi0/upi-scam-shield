<p align="center">
  <img src="/userdata/administrator/upi-scam-shield/docs/assets/ banner.png" alt="UPI Scam Shield Banner" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/JineshShingvi0/upi-scam-shield/actions/workflows/security.yml">
    <img src="https://github.com/JineshShingvi0/upi-scam-shield/actions/workflows/security.yml/badge.svg" alt="Security Checks CI" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Scikit--Learn-Local%20ML-F7931E?logo=scikitlearn&logoColor=white" alt="Scikit-Learn" />
  <img src="https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-4285F4?logo=google&logoColor=white" alt="Gemini 3.5 Flash-Lite" />
  <img src="https://img.shields.io/badge/Supabase-Postgres%20%2B%20Auth-3ECF8E?logo=supabase&logoColor=white" alt="Supabase" />
  <img src="https://img.shields.io/badge/Redis-Cache%20%26%20Rate%20Limit-DC382D?logo=redis&logoColor=white" alt="Redis" />
</p>

<h3 align="center">
  Real-time, hybrid AI protection against Indian UPI &amp; SMS payment scams — delivering explainable Hindi &amp; English verdicts in milliseconds.
</h3>

---

## Why UPI Scam Shield?

Millions of everyday UPI users in India face fast-moving social engineering attacks—**electricity disconnection threats**, **fake bank KYC alerts**, **OLX/refund QR debit traps**, **disguised collect requests**, and **mistaken-transfer scams**. Traditional spam filters either react too slowly or output technical jargon that first-time smartphone users cannot act on under pressure.

**UPI Scam Shield** gives users an immediate, calm, and unmistakable verdict **before they pay or scan**:

- **Sub-100ms Core Scans:** Combines a deterministic fraud rule engine, a local `scikit-learn` TF-IDF + Logistic Regression classifier, and in-memory + Redis community reputation lookups without waiting on remote database writes.
- **QR Debit-vs-Credit Guard:** Decodes `upi://pay` QR payloads locally (`pyzbar` + OpenCV fallback) and explicitly warns users when a "refund" or "cashback" QR code will actually **deduct** money from their bank account.
- **Multimodal Deep AI Inspection:** Optional asynchronous inspection via **Gemini 3.5 Flash-Lite** analyzes payment screenshots and subtle Hinglish persuasion tactics without slowing down the instant verdict.
- **Built for Accessibility:** Plain-language guidance in **English and Hindi**, browser **voice input & voice readout** (Web Speech API), one-tap **Copy Family Warning**, and a responsive Light/Dark fintech UI.

---

## Core Features

### 1. Four-Mode Instant Scanner (`/`)
| Mode | What It Checks | Under the Hood |
|---|---|---|
| **SMS / WhatsApp Text** | Threatening KYC/utility messages, Hinglish mistaken transfers, lottery/job deposit traps, shortened links & APKs | Rule Engine + Local ML Classifier + RapidFuzz + Redis Cache |
| **QR Code Upload** | Detects `upi://pay` debit requests disguised as refunds, cashbacks, or OLX buyer credits | `pyzbar` + OpenCV `QRCodeDetector` + URI parser |
| **Payment Screenshot** | Extracts text and embedded QR codes from GPay/PhonePe/Paytm/SMS screenshots | Local `RapidOCR` + QR Detector + Optional Gemini Vision |
| **UPI ID / VPA Check** | Flags look-alike bank handles (`sbi-kyc-update@ybl`), spoofed merchant names, and community-reported handles | Fuzzy brand impersonation check + Hot Community Reputation |

### 2. Explainable Verdict & Accessibility
- **Animated Radial Risk Gauge (`0–100`)** categorized into **Safe**, **Caution**, and **High Risk**.
- **Transparent Score Breakdown:** Displays exact contributions from the **Rules Engine**, **ML Model**, and **Community Boost**, plus specific red-flag codes and ML trigger keywords.
- **Bilingual Hindi + English Action Banner:** One unmistakable next step with **Listen (English)** and **हिंदी सुनें (Hindi)** voice playback.
- **Voice Dictation:** Users can speak what a suspicious caller told them directly into the scanner.

### 3. Live Community Intelligence Dashboard (`/dashboard`)
- Real-time KPI metrics (**Total Scans**, **High-Risk Blocked**, **Community Reports**, **Flagged Handles**) backed by Supabase PostgreSQL and cached in Redis (15-second TTL with instant invalidation on new reports).
- Interactive **Chart.js** breakdown of top reported Indian scam categories.
- Searchable feed of newly flagged UPI IDs, phone numbers, and scam URLs.
- **Branded Google Sign-In** (Google Identity Services `signInWithIdToken` + Supabase Auth) to prevent report spam and power immediate reputation boosts across all future scans.
- **False-Positive Appeal Flow** with server-side scan ownership verification so users can help calibrate ML/rule accuracy.

---

## System Architecture

```mermaid
flowchart LR
    U[User Browser<br/>Tailwind + Lucide + Voice API] -->|4 Scan Modes| API[FastAPI Backend<br/>Security Headers + CORS + Rate Limit]
    API --> CACHE{Redis Cache<br/>& Hot Reputation}
    CACHE -->|Hit <10ms| U
    CACHE -->|Miss| HYBRID[Hybrid Detection Engine<br/>Rules + RapidFuzz + Local ML + QR/OCR]
    HYBRID -->|Instant Verdict <100ms| U
    HYBRID -.->|BackgroundTasks| DB[(Supabase PostgreSQL<br/>scan_logs & community_reports)]
    U -->|Optional Deep Check| GEM[Gemini 3.5 Flash-Lite<br/>Multimodal & Hinglish Analysis]
    U -->|Google ID Token| AUTH[Supabase Auth + JWKS Verification]
```

---

## Security & Production Hardening

UPI Scam Shield is built with defense-in-depth practices across application, transport, and supply-chain layers:

- **Secrets & Environment Hygiene:** Zero hardcoded credentials; strict typed settings via `pydantic-settings`; `.env` and trained model artifacts excluded via `.gitignore`; Swagger/ReDoc (`/docs`, `/redoc`, `/openapi.json`) disabled automatically when `ENVIRONMENT=production`.
- **Auth & Access Control:** Passwordless Google OAuth via Supabase Auth with local JWKS JWT verification; server-side authentication and **ID-swap (IDOR) ownership checks** on false-positive reviews; authenticated community reporting.
- **Browser & Transport Headers:** Strict explicit `ALLOWED_ORIGINS` CORS policy (no wildcard `*` with credentials), `TrustedHostMiddleware` in production, `Content-Security-Policy`, `Strict-Transport-Security` (HSTS), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `Permissions-Policy`.
- **Input & Upload Validation:** All Pydantic request schemas enforce `extra="forbid"` (rejecting unexpected fields), strict length/range limits, parameterized SQL queries via `psycopg`, and image upload size + magic-byte signature verification (PNG, JPEG, WebP only).
- **Two-Layer Rate Limiting & Safe Logging:** Global per-IP Redis cap (`120 req/min`) plus per-endpoint/per-user limits; structured logs emit only `request_id`, method, path, status, and latency (zero tokens, raw messages, or PII); sanitized 500 error responses.
- **Automated Security CI:** GitHub Actions workflow (`.github/workflows/security.yml`) runs `pip-audit` (dependency CVE scanning) and `bandit` (SAST) on every push and pull request.

---

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Uvicorn, Pydantic v2, `psycopg` (Supabase Transaction Pooler compatible)
- **AI & Computer Vision:** `scikit-learn` (TF-IDF + Logistic Regression), `rapidfuzz`, `pyzbar`, OpenCV, `rapidocr-onnxruntime`, Google `google-genai` (`gemini-3.5-flash-lite`)
- **Data & Auth:** Supabase PostgreSQL, Supabase Auth (Google Identity Services), Redis
- **Frontend:** Vanilla JS, Tailwind CSS, Lucide Icons, Chart.js, Web Speech API
- **Security & DevOps:** `pip-audit`, `bandit`, GitHub Actions CI

---

## Project Structure

```text
upi-scam-shield/
├── .github/
│   └── workflows/
│       └── security.yml             # Automated pip-audit (CVE) & Bandit (SAST) CI
├── docs/
│   └── assets/
│       ├── banner.png               # Repository hero banner
│       └── thumbnail.png            # App social preview thumbnail
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes_scan.py       # /api/scan/{text,upi,qr,screenshot,deep-ai/*}
│   │   │   └── routes_reports.py    # /api/reports, /api/dashboard/stats, /api/review/false-positive
│   │   ├── core/
│   │   │   ├── auth.py              # Supabase JWKS JWT verification
│   │   │   ├── config.py            # Typed environment & security settings
│   │   │   ├── database.py          # psycopg connection pool (PgBouncer safe)
│   │   │   └── redis_client.py      # Scan cache, dashboard cache, rate limiter, reputation
│   │   ├── repositories/
│   │   │   └── scam_repo.py         # Parameterized PostgreSQL queries & ownership checks
│   │   ├── schemas/
│   │   │   └── scan_schemas.py      # Strict Pydantic models (extra="forbid")
│   │   ├── services/
│   │   │   ├── gemini_service.py    # Async Gemini 3.5 Flash-Lite analyzer
│   │   │   ├── ml_classifier.py     # Local TF-IDF + Logistic Regression inference
│   │   │   ├── qr_decoder.py        # pyzbar + OpenCV QR decoding & RapidOCR
│   │   │   ├── rule_engine.py       # Deterministic UPI/KYC/QR/fuzzy impersonation rules
│   │   │   ├── scan_orchestrator.py # Hybrid fusion + BackgroundTasks async logging
│   │   │   └── verdict_formatter.py # Plain-language English & Hindi templates
│   │   └── main.py                  # FastAPI app, CSP/HSTS/CORS middleware, static serving
│   ├── ml/
│   │   ├── data/
│   │   │   └── indian_upi_scams.csv # Curated Indian UPI/SMS scam dataset
│   │   └── train_model.py           # Dataset generator, trainer & evaluator
│   ├── supabase/
│   │   └── schema.sql               # PostgreSQL tables & indexes
│   ├── .env.example                 # Safe environment variable template
│   └── requirements.txt             # Pinned Python dependencies
└── frontend/
    ├── css/
    │   └── styles.css               # Theme tokens, glassmorphism, radial gauge, dropzones
    ├── js/
    │   ├── dashboard.js             # Chart.js live dashboard & searchable handle table
    │   ├── scanner.js               # 4-tab scanner, drag-and-drop, Deep AI & modals
    │   ├── supabase-auth.js         # Branded Google Sign-In, theme manager & toasts
    │   └── voice.js                 # Hindi & English Web Speech input/output
    ├── dashboard.html               # Community intelligence dashboard UI
    └── index.html                   # Main 4-tab scanner UI
```

---

## Local Setup & Quick Start

### 1. Prerequisites
- Python **3.11+**
- System `zbar` library (required by `pyzbar` for QR decoding):
  ```bash
  # Debian / Ubuntu
  sudo apt-get update && sudo apt-get install -y libzbar0
  ```
- A **Supabase** project (with `backend/supabase/schema.sql` executed in the SQL Editor and Google provider enabled)
- **Redis** running locally (`redis://localhost:6379/0`) or via Upstash
- A **Google Gemini API Key** (`gemini-3.5-flash-lite`)

### 2. Clone & Install Dependencies
```bash
git clone [https://github.com/JineshShingvi0/upi-scam-shield.git](https://github.com/JineshShingvi0/upi-scam-shield.git)
cd upi-scam-shield

python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### 3. Configure Environment Variables
Copy the template and fill in your credentials:
```bash
cp backend/.env.example backend/.env
```

Key variables in `backend/.env`:
```env
ENVIRONMENT=development
DATABASE_URL=postgresql://postgres.<project-ref>:<password>@[aws-0-ap-south-1.pooler.supabase.com:6543/postgres](https://aws-0-ap-south-1.pooler.supabase.com:6543/postgres)
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_PUBLISHABLE_KEY=<your-publishable-key>
GOOGLE_CLIENT_ID=<your-web-client-id>.apps.googleusercontent.com
REDIS_URL=redis://localhost:6379/0
GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-3.5-flash-lite
ALLOWED_ORIGINS=http://localhost:8000
ALLOWED_HOSTS=localhost,127.0.0.1
MAX_UPLOAD_MB=5
```

### 4. Train the Local ML Model
```bash
python backend/ml/train_model.py
```
This builds `backend/ml/artifacts/scam_model.joblib` and prints accuracy, precision/recall/F1, and single-sample inference latency.

### 5. Run the Application
```bash
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Open **`http://localhost:8000`** in your browser (use `localhost`, not `0.0.0.0`, so Google Sign-In origins match).
- **Scanner UI:** `http://localhost:8000/`
- **Live Dashboard:** `http://localhost:8000/dashboard`
- **API Docs (Dev Mode Only):** `http://localhost:8000/docs`

---

## API Reference

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` | Public | Service health check |
| `GET` | `/api/config/public` | Public | Browser-safe Supabase URL, publishable key & Google Client ID |
| `POST` | `/api/scan/text` | Optional | Fast hybrid scan for SMS/WhatsApp/call text |
| `POST` | `/api/scan/upi` | Optional | Check a UPI handle, merchant name, amount & note |
| `POST` | `/api/scan/qr` | Optional | Decode uploaded QR image & detect debit-vs-credit traps |
| `POST` | `/api/scan/screenshot` | Optional | Extract OCR text + QR from payment/SMS screenshots |
| `POST` | `/api/scan/deep-ai/text` | Optional | Gemini 3.5 Flash-Lite text social-engineering analysis |
| `POST` | `/api/scan/deep-ai/image` | Optional | Gemini 3.5 Flash-Lite multimodal screenshot inspection |
| `GET` | `/api/dashboard/stats` | Public | Live KPIs, top scam categories & flagged handles (Redis cached) |
| `POST` | `/api/reports` | **Required (JWT)** | Publish a scam UPI ID/phone/URL to Postgres, Redis & live RAM cache |
| `POST` | `/api/review/false-positive` | **Required (JWT)** | Flag an inaccurate scan verdict (enforces scan ownership) |

---

## Running Security Scans Locally

```bash
pip install pip-audit bandit
pip-audit -r backend/requirements.txt
bandit -r backend/app -ll
```

---

## Disclaimer

UPI Scam Shield is an educational and preventive fraud-awareness tool. Always verify urgent banking, electricity, or refund claims directly through your official bank app or verified helpline (**1930** — National Cyber Crime Helpline, India). Never enter your UPI PIN or scan a QR code to receive money.
