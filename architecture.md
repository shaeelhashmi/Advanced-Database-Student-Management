# SkillFolio — System Architecture

## 1. Overview

**SkillFolio** is a full-stack Students Skill Portfolio application designed around a decoupled static frontend, an asynchronous Python REST API, and a cloud-hosted MongoDB Atlas document database.

```mermaid
flowchart LR
    U[Browser / Client] -->|HTTPS Static Assets| V[Vercel CDN\nfrontend/]
    U -->|HTTPS REST JSON /api/*| R[Render Web Service\nFastAPI + Uvicorn]
    R -->|Async Motor Driver\nTLS / SRV| M[(MongoDB Atlas\nstudent_portfolio.students)]
```

## 2. Repository Structure

```text
advanced_db_assignment/
├── backend/
│   ├── __init__.py          # Package marker for root-level imports
│   ├── main.py              # FastAPI app, CORS, lifespan, REST routes
│   ├── database.py          # Async Motor client, serialization, seed logic
│   ├── models.py            # Pydantic v2 request/response schemas
│   ├── requirements.txt     # Python dependencies
│   └── .env.example         # Environment variable template (secrets excluded)
├── frontend/
│   ├── index.html           # Semantic HTML5 shell, Google Fonts, modals
│   ├── styles.css           # Light/dark tokens, bento grid, responsive & print CSS
│   ├── config.js            # Environment-aware API_BASE_URL resolution
│   └── app.js               # State, API client, SVG radar chart, CRUD & filters
├── tests/
│   └── test_api.py          # Pytest suite using FastAPI TestClient & FakeCollection
├── render.yaml              # Render Blueprint for FastAPI deployment
├── vercel.json              # Vercel static output configuration (frontend/)
├── architecture.md          # This architecture document
└── README.md                # Setup and usage documentation
```

## 3. Backend Architecture (`backend/`)

- **Framework**: FastAPI (`backend/main.py`) served by Uvicorn. Supports both local root imports (`uvicorn backend.main:app`) and Render `rootDir: backend` imports (`uvicorn main:app`).
- **Database Driver**: `motor` (`AsyncIOMotorClient`) connecting to MongoDB Atlas using `MONGODB_URI` and `MONGODB_DB` (default: `student_portfolio`).
- **Startup & Seeding**: FastAPI `lifespan` initializes the Motor client and runs `seed_if_empty()`, which inserts 6 initial sample student portfolios into `students` only when the collection is empty.
- **CORS**: Configured via `CORS_ORIGINS` (defaults to `*`) so the Vercel frontend can call the Render API cross-origin.

### MongoDB Document Schema (`student_portfolio.students`)

Each student portfolio is stored as a self-contained document with embedded skills, projects, and certifications for single-query reads and atomic updates:

```json
{
  "_id": "ObjectId",
  "name": "Aisha Khan",
  "email": "aisha.khan@university.edu",
  "major": "Computer Science",
  "year": "Senior",
  "avatar_color": "#4f46e5",
  "bio": "Full-stack engineer focused on distributed systems...",
  "github_url": "https://github.com/aishakhan-dev",
  "linkedin_url": "https://linkedin.com/in/aishakhan-dev",
  "portfolio_url": "https://aishakhan.dev",
  "skills": [
    { "name": "TypeScript", "category": "Frontend", "proficiency": 5 }
  ],
  "projects": [
    {
      "title": "PulseBoard Analytics",
      "description": "Real-time campus event telemetry dashboard...",
      "tech_stack": ["React", "TypeScript", "FastAPI", "MongoDB"],
      "url": "https://github.com/aishakhan-dev/pulseboard"
    }
  ],
  "certifications": [
    {
      "name": "AWS Certified Developer – Associate",
      "issuer": "Amazon Web Services",
      "year": 2025,
      "credential_id": "AWS-DEV-94821"
    }
  ],
  "created_at": "2026-12-15T07:00:00+00:00"
}
```

### REST API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | Service metadata and links to `/api/health` and `/docs` |
| `GET` | `/api/health` | Verifies MongoDB Atlas connectivity (`ping`) |
| `POST` | `/api/auth/register` | Registers a new student account and returns a JWT |
| `POST` | `/api/auth/login` | Authenticates student or admin and returns a JWT |
| `GET` | `/api/auth/me` | Returns authenticated user, `portfolio_id`, and any deletion notice |
| `GET` | `/api/me/portfolio` | Student-only: returns own portfolio including hidden GitHub repos |
| `GET` | `/api/github/repos` | Student-only: fetches public GitHub repositories (`private == false`) |
| `GET` | `/api/students` | Lists/filters students (`q`, `skill`, `category`, `min_proficiency`, `year`) |
| `GET` | `/api/students/{student_id}` | Returns a single student portfolio (`400` invalid ID, `404` missing) |
| `POST` | `/api/students` | Student-only: creates own portfolio (`409` if already exists) |
| `PUT` | `/api/students/{student_id}` | Student-only: updates own portfolio while preserving `reviews` |
| `DELETE` | `/api/students/{student_id}` | Admin-only: deletes portfolio with required `reason` logged to `deletion_logs` |
| `POST` | `/api/students/{student_id}/reviews` | Admin-only: adds a 1–5 star review & comment |
| `DELETE` | `/api/students/{student_id}/reviews/{review_id}` | Admin-only: removes a review |
| `GET` | `/api/admin/deletion-logs` | Admin-only: lists portfolio deletion audit records |
| `GET` | `/api/stats` | Computes cohort totals, average proficiency, category distribution, and top skills |

## 4. Frontend Architecture (`frontend/`)

- **Zero-Build Static App**: Plain HTML5, CSS3, and modular vanilla JavaScript served directly from `frontend/` with no bundler required.
- **API Routing (`config.js`)**: Automatically targets `http://localhost:8000` when opened on `localhost`/`127.0.0.1`/`file://`, and targets the deployed Render URL (`https://advanced-database-student-management-1.onrender.com`) on Vercel.
- **Design System (`styles.css`)**:
  - Light/dark theme tokens (`[data-theme="light"]` / `[data-theme="dark"]`) persisted in `localStorage`.
  - Typography: **Montserrat** (display/headings), **Roboto** (body/UI), and **Lora** (serif accents/bios) with `tabular-nums` for metrics.
  - Responsive bento-card grid, horizontal category pill filters, `@media (hover: hover)` guards, `:focus-visible` rings, modal scroll containment (`overscroll-behavior: contain`), and `@media print` profile styling.
- **Interactive Features (`app.js`)**:
  - Cohort KPI cards, category distribution bars, and clickable top-skills cloud.
  - Debounced search and multi-facet filtering synced with category pills.
  - Student Detail modal with custom inline **SVG 6-axis Radar Chart**, proficiency bars, project cards, certifications, shareable `?student=<id>` deep links, JSON export, and Print/PDF output.
  - Full CRUD modal with dynamic skill, project, and certification row builders, plus accessible focus management (`inert` background and focus restoration).

## 5. Testing Strategy (`tests/test_api.py`)

Automated backend tests use `pytest` and FastAPI's `TestClient` with FastAPI dependency overrides (`get_collection`, `check_db_health`) backed by an in-memory async `FakeCollection`. This verifies health checks, seeding, multi-parameter filtering, full CRUD lifecycle, error handling (`400`/`404`), and cohort statistics deterministically without requiring live Atlas credentials.

## 6. Deployment & Security

- **Vercel (Frontend)**: `vercel.json` serves `frontend/` as static output on every push to `main`.
- **Render (Backend)**: `render.yaml` deploys `backend/` as a Python web service (`uvicorn main:app --host 0.0.0.0 --port $PORT`).
- **Secrets Management**: `backend/.env` and `backend/.venv/` are excluded via `.gitignore`. Production secrets (`MONGODB_URI`) are injected exclusively through Render Environment Variables and never committed to git.

