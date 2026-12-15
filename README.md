# SkillFolio — Students Skill Portfolio

Full-stack **Students Skill Portfolio** web application featuring a multi-student directory, cohort-level skill analytics, individual student portfolio views (skills, proficiency bars, SVG category radar chart, projects, certifications), full CRUD, search/filtering, shareable links, and JSON/print export.

## Architecture

- **Frontend (`frontend/`)**: Static HTML/CSS/JS bento-card dashboard with dark/light theme toggle and **Montserrat**, **Roboto**, and **Lora** (serif) typography. Deployed on **Vercel** (`vercel.json`).
- **Backend (`backend/`)**: Asynchronous **FastAPI** REST API (`motor` + `pymongo`). Deployed on **Render** (`render.yaml`).
- **Database**: **MongoDB Atlas** (`MONGODB_URI`, `MONGODB_DB=student_portfolio`), automatically seeded with 6 sample student portfolios on first startup when empty.

## Local Setup

1. **Create and activate virtual environment & install dependencies:**
   ```bash
   python3 -m venv backend/.venv
   backend/.venv/bin/pip install -r backend/requirements.txt
   ```

2. **Configure MongoDB Atlas:**
   ```bash
   cp backend/.env.example backend/.env
   ```
   Edit `backend/.env` and set your `MONGODB_URI`.

3. **Start the FastAPI backend (Terminal 1):**
   ```bash
   backend/.venv/bin/uvicorn backend.main:app --reload --port 8000
   ```

4. **Start the static frontend (Terminal 2):**
   ```bash
   python3 -m http.server 3000 -d frontend
   ```
   Open `http://localhost:3000` in your browser.

## Deployment

- **Render (Backend)**: Connect this repository on Render using `render.yaml` (`rootDir: backend`) and set `MONGODB_URI` (and optionally `CORS_ORIGINS`) in Render Environment Variables.
- **Vercel (Frontend)**: Update `RENDER_API_URL` in `frontend/config.js` to your Render service URL, then push to trigger Vercel CI/CD (`outputDirectory: frontend`).

## REST API Endpoints

- `GET /api/health` — Database connectivity check
- `POST /api/auth/register` — Register a student account (returns JWT)
- `POST /api/auth/login` — Sign in as student or admin (returns JWT)
- `GET /api/auth/me` — Current user profile, portfolio ID, and deletion notice
- `GET /api/me/portfolio` — Authenticated student's portfolio (includes hidden GitHub repos)
- `GET /api/github/repos?github_url=...` — Fetch public GitHub repositories for a student
- `GET /api/students` — List/filter students (`q`, `skill`, `category`, `min_proficiency`, `year`)
- `GET /api/students/{student_id}` — Get a single student portfolio
- `POST /api/students` — Create the signed-in student's portfolio
- `PUT /api/students/{student_id}` — Update the signed-in student's own portfolio
- `DELETE /api/students/{student_id}` — Admin-only deletion with required review/reason (`{"reason": "..."}`)
- `POST /api/students/{student_id}/reviews` — Admin-only add review
- `DELETE /api/students/{student_id}/reviews/{review_id}` — Admin-only remove review
- `GET /api/admin/deletion-logs` — Admin-only deletion audit log

## Default Admin & Auth Environment Variables

- `JWT_SECRET` — Secret key for signing HS256 JWTs
- `ADMIN_EMAIL` (default: `shaeel`) & `ADMIN_PASSWORD` (default: `admin123`) — Seeded admin account on startup
- `GITHUB_TOKEN` (optional) — Personal access token to increase GitHub public API rate limits

## Running Tests

```bash
backend/.venv/bin/pytest tests/test_api.py -v
```
