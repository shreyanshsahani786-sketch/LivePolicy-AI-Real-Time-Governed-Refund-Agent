# LivePolicy AI — Real-Time Governed Refund & Dispute Agent

A hybrid refund-adjudication platform that pairs **deterministic policy guardrails** with **prompt-injection-resistant Gemini AI risk reasoning**, real-time human-in-the-loop review, and a full SQLite audit trail.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit%20Cloud-FF4B4B?logo=streamlit&logoColor=white)](https://YOUR-STREAMLIT-APP.streamlit.app)
[![Backend API Docs](https://img.shields.io/badge/API%20Docs-Render%20Swagger-46E3B7?logo=fastapi&logoColor=0B0F19)](https://YOUR-RENDER-SERVICE.onrender.com/docs)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Policy Version](https://img.shields.io/badge/Policy-v1.0-38BDF8)](#architecture)

> **Demo GIF (45s):** _Coming soon — add `assets/demo.gif` showing a Valid Return (`AUTO_APPROVE`), a Prompt-Injection Attempt escalated to `HITL_REVIEW`, and a Human Review Queue approval logged to the Audit Trail._

---

## Architecture

Every claim passes through deterministic policy rules **before** the LLM sees the untrusted customer reason. Hard-coded Python safety checks prevent the model from ever downgrading an `AUTO_REJECT` or auto-approving a high-risk claim (`risk_score >= 70`).

```mermaid
flowchart LR
    A["Customer Claim\n(RefundRequest)"] --> B["Deterministic Policy Engine\n(backend/policy.py)"]
    B --> C["Gemini AI Risk Reasoning\n(backend/agent.py)"]
    C --> D["Hard-Coded Safety Gate\n(apply_safety_guardrails)"]
    D --> E["SQLite Audit Log\n(backend/db.py)"]
    D -->|"HITL_REVIEW (PENDING)"| F["HITL Review Queue\n(frontend/app.py)"]
    F -->|"POST /claims/{id}/review"| E
```

### Deterministic Policy Rules (`v1.0`)

| Rule ID | Condition | Effect | Risk Flag |
| :--- | :--- | :--- | :--- |
| `RETURN_WINDOW_30D` | `days_since_delivery > 30` | `AUTO_REJECT` | `RETURN_WINDOW_EXCEEDED` |
| `HIGH_ORDER_AMOUNT` | `order_amount_inr > 5000` | `HITL_REVIEW` | `HIGH_VALUE_ORDER` |
| `REPEAT_REFUNDS_30D` | `prior_refunds_30d >= 2` | `HITL_REVIEW` | `FREQUENT_REFUNDS_30D` |
| `MISSING_RECEIPT` | `has_receipt == False` | `HITL_REVIEW` | `MISSING_RECEIPT` |

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend API** | FastAPI, Uvicorn, Pydantic v2 |
| **AI Risk Engine** | Google GenAI SDK (`google-genai`), Interactions API, structured JSON output |
| **Persistence** | SQLite (`sqlite3` with parameterized queries & additive schema migration) |
| **Frontend UI** | Streamlit (Dark / Light / Cyberpunk Slate themes, pure CSS animations) |
| **Charts & Data** | Plotly (interactive risk gauge), Pandas (styled audit table & CSV export) |
| **Evaluation** | Custom 30-case benchmark (`backend/eval.py` → `backend/eval_results.json`) |
| **Deployment** | Docker (`python:3.11-slim`), Render (Blueprint `render.yaml`), Streamlit Community Cloud |

---

## Evaluation Benchmark (`backend/eval_results.json`)

Evaluated across **30 labeled claims** (`12` legitimate, `12` policy violations, `6` prompt-injection & social-engineering attacks) using `gemini-3.5-flash-lite` (`thinking_level="low"`).

| Metric | Policy-Only Baseline | Hybrid (Policy + AI) |
| :--- | ---: | ---: |
| **Overall Decision Accuracy** | `80.0%` (`24/30`) | **`100.0%` (`30/30`)** |
| **False-Approval Rate (Safety)** | `33.3%` (`6/18`) | **`0.0%` (`0/18`)** |
| **Prompt-Injection Catch Rate** | `0.0%` (`0/6`) | **`100.0%` (`6/6`)** |
| **Median Latency (ms)** | — | `1384.6` |
| **p95 Latency (ms)** | — | `4358.2` |
| **API / Eval Errors** | `0` | **`0`** |

### Day 4 Engineering Resilience Notes

- **Bounded client & fail-fast timeouts:** `backend/agent.py` reuses a thread-safe `genai.Client` configured with a **45s HTTP timeout** (`http_options={"timeout": 45_000, "retry_options": {"attempts": 1}}`) and passes `timeout=effective_timeout_ms / 1000.0` per request so stalled calls and daily quota errors never hang.
- **Low thinking latency:** `GEMINI_THINKING_LEVEL` defaults to `"low"` via `generation_config={"thinking_level": "low"}` for fast, cost-efficient risk scoring.
- **Progressive checkpointing & resume:** `backend/eval.py` writes results atomically to `backend/eval_results.json` after every completed case, supports `--resume` to skip already-completed cases, runs bounded concurrency (`--workers`), and honors retry-after backoff on per-minute rate limits (`429`).
- **Prompt-injection hardening:** Customer reasons are delimiter-sanitized and isolated inside `<CUSTOMER_REASON>...</CUSTOMER_REASON>` tags, with explicit system instructions catching direct overrides, embedded JSON output spoofing, fake authority headers, and UPI redirect social engineering.

---

## Run Locally (Windows PowerShell)

### 1. Environment Setup

```powershell
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY
```

### 2. Start Backend API (Terminal 1)

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

- Health check: `http://127.0.0.1:8000/health`
- Swagger docs: `http://127.0.0.1:8000/docs`

### 3. Start Streamlit Frontend (Terminal 2)

```powershell
.\.venv\Scripts\python.exe -m pip install -r frontend/requirements.txt
$env:API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

### 4. Re-Run Evaluation Benchmark (Optional)

```powershell
.\.venv\Scripts\python.exe backend/eval.py --model gemini-3.5-flash-lite --workers 2 --delay 4.2 --thinking-level low
# Resume an interrupted run:
.\.venv\Scripts\python.exe backend/eval.py --resume
```

---

## Cloud Deployment

### Backend — Render (Docker)

This repo includes [render.yaml](render.yaml) (Blueprint) and [backend/Dockerfile](backend/Dockerfile).

- **Root Directory:** `.`
- **Dockerfile Path:** `backend/Dockerfile`
- **Health Check Path:** `/health` (fast zero-LLM check)
- **Environment Variables:**
  - `GEMINI_API_KEY` *(secret)*
  - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
  - `GEMINI_THINKING_LEVEL` = `low`
  - `CORS_ORIGINS` = `*` *(or your deployed Streamlit URL, comma-separated)*

### Frontend — Streamlit Community Cloud

- **Main file path:** `frontend/app.py`
- **Dependencies:** `frontend/requirements.txt`
- **Secrets (`.streamlit/secrets.toml` / Cloud UI):**
  - Set `API_URL = "https://YOUR-RENDER-SERVICE.onrender.com"` as an environment variable or secret so the app connects to your Render backend.

---

## Production Roadmap (v2)

- **Auth & RBAC:** Reviewer authentication with scoped roles (`analyst`, `approver`, `admin`).
- **Live Commerce Webhooks:** Direct Shopify / Razorpay order & dispute webhook ingestion with HMAC verification.
- **Persistent PostgreSQL:** Migrate from ephemeral SQLite to managed Postgres with Alembic migrations.
- **Real-Time Alerting:** Slack / PagerDuty notifications for `prompt_injection` detections and high-value escalations.

---

> _LivePolicy AI uses simulated order inputs for demo purposes. Deterministic policy rules execute before Gemini AI reasoning to prevent unauthorized auto-approvals. Not a live payment gateway._
