# Backend REST API (FastAPI + PyMongo Async)

Asynchronous REST API connecting to the MongoDB sharded cluster through `mongos` (`mongodb://localhost:27017`).

## Setup & Installation

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Environment Variables (`.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `MONGODB_URI` | `mongodb://localhost:27017` | Connection string pointing to `mongos` |
| `DATABASE_NAME` | `UniversityDB` | Sharded MongoDB database |
| `COLLECTION_NAME` | `students` | Sharded collection |
| `PORT` | `8000` | API listening port |

## Run Server

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | API and MongoDB (`mongos`) connectivity status |
| `GET` | `/api/students` | List students (`search`, `department`, `page`, `limit`) |
| `GET` | `/api/students/{studentId}` | Retrieve single student by `studentId` |
| `POST` | `/api/students` | Create a new student (`201`, `400` validation, `409` duplicate) |
| `PUT` | `/api/students/{studentId}` | Update editable fields (`200`, `400`, `404`) |
| `DELETE` | `/api/students/{studentId}` | Delete a student (`200`, `404`) |

