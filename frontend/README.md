# Frontend CRUD Application (HTML / CSS / JavaScript)

Plain HTML, CSS, and JavaScript web interface for managing `UniversityDB.students` through the FastAPI backend.

## Features

- Live API and MongoDB (`mongos`) health status indicator
- Paginated student directory (`studentId`, `name`, `department`, `semester`, `email`, `cgpa`)
- Search by student name, filter by department, and direct lookup by `studentId`
- Add Student modal, View Details modal, pre-filled Edit Student modal, and Delete Confirmation dialog
- Request-in-flight loading indicator and duplicate-submit protection

## Run Instructions

1. Ensure the MongoDB sharded cluster and FastAPI backend (`http://127.0.0.1:8000`) are running.
2. Serve the `frontend/` directory over HTTP:
   ```bash
   cd frontend
   python3 -m http.server 8080
   ```
3. Open `http://127.0.0.1:8080` in your browser.

