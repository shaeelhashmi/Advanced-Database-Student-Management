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
- `GET /api/students` — List/filter students (`q`, `skill`, `category`, `min_proficiency`, `year`)
- `GET /api/students/{student_id}` — Get a single student portfolio
- `POST /api/students` — Create a new student portfolio
- `PUT /api/students/{student_id}` — Update an existing student portfolio
- `DELETE /api/students/{student_id}` — Delete a student portfolio
- `GET /api/stats` — Cohort skill distribution, averages, and top skills

## Running Tests

```bash
backend/.venv/bin/pytest tests/test_api.py -v
```
