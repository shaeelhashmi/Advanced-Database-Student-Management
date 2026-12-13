# Assignment 3: Self-Managed MongoDB Sharded Cluster & Full-Stack CRUD Application

**Course:** Advanced Databases  
**Group Members:** _[Add Member 1 Name & ID]_, _[Add Member 2 Name & ID]_  
**Date:** 13 December 2026

---

## 1. Architecture Overview & Port Table

The system deploys a 6-node self-managed MongoDB 9.0.8 sharded cluster on Docker (`default` context, host networking), a Python/FastAPI asynchronous REST API (`backend/`) connected exclusively through `mongos`, and a plain HTML/CSS/JavaScript CRUD web application (`frontend/`).

```mermaid
flowchart LR
  UI["Frontend (HTML/CSS/JS)<br/>http://127.0.0.1:8080"] -->|HTTP REST| API["FastAPI Backend<br/>http://127.0.0.1:8000"]
  API -->|"mongodb://localhost:27017"| Mongos["mongos Query Router<br/>localhost:27017"]
  Mongos -->|"Routing Metadata"| Cfg["Config Server Replica Set (cfgRS)<br/>27019, 27020, 27021"]
  Mongos -->|"Hashed studentId"| S1["Shard 1 (shard1RS)<br/>localhost:27018"]
  Mongos -->|"Hashed studentId"| S2["Shard 2 (shard2RS)<br/>localhost:27022"]
```

| Component | Container Name | Replica Set / Role | Host & Port |
| --- | --- | --- | --- |
| Config Server 1 | `mongo-cfg1` | `cfgRS` (Config Server) | `localhost:27019` |
| Config Server 2 | `mongo-cfg2` | `cfgRS` (Config Server) | `localhost:27020` |
| Config Server 3 | `mongo-cfg3` | `cfgRS` (Config Server) | `localhost:27021` |
| Shard 1 | `mongo-shard1` | `shard1RS` (Shard Server) | `localhost:27018` |
| Shard 2 | `mongo-shard2` | `shard2RS` (Shard Server) | `localhost:27022` |
| Query Router | `mongo-mongos` | `mongos` (Router) | `localhost:27017` |
| FastAPI Backend | Host Process | REST API (`uvicorn`) | `127.0.0.1:8000` |
| Frontend UI | Host Process | Static HTML/CSS/JS (`http.server`) | `127.0.0.1:8080` |

---

## 2. Cluster Setup Steps

1. **Define & start containers:** [cluster/docker-compose.yml](cluster/docker-compose.yml) runs `mongodb/mongodb-community-server:9.0-ubi9-slim` for all 6 nodes with named Docker volumes (`cfg1_data`, `cfg2_data`, `cfg3_data`, `shard1_data`, `shard2_data`).
2. **Initialize replica sets & sharding:** [cluster/init-cluster.sh](cluster/init-cluster.sh) starts the 5 `mongod` nodes first, initiates `cfgRS`, `shard1RS`, and `shard2RS`, waits for `PRIMARY` elections, starts `mongos`, adds both shards, enables sharding on `UniversityDB`, creates a hashed index `{ studentId: "hashed" }`, shards `UniversityDB.students`, and seeds 1,000 student documents.

```bash
bash cluster/init-cluster.sh
```

---

## 3. Cluster Verification & Conceptual Explanations (Part D2)

### 3.1 Replica Set & Shard Status Outputs

- **Config Server Replica Set (`cfgRS`)** — captured in [evidence/cluster/cfgRS_status.txt](evidence/cluster/cfgRS_status.txt):
  - `localhost:27021` -> `PRIMARY` (`health: 1`)
  - `localhost:27019` -> `SECONDARY` (`health: 1`)
  - `localhost:27020` -> `SECONDARY` (`health: 1`)
- **Shard 1 (`shard1RS`)** — captured in [evidence/cluster/shard1RS_status.txt](evidence/cluster/shard1RS_status.txt):
  - `localhost:27018` -> `PRIMARY` (`health: 1`)
- **Shard 2 (`shard2RS`)** — captured in [evidence/cluster/shard2RS_status.txt](evidence/cluster/shard2RS_status.txt):
  - `localhost:27022` -> `PRIMARY` (`health: 1`)

- **Shard Distribution (`db.students.getShardDistribution()`)** — captured in [evidence/cluster/shard_distribution.txt](evidence/cluster/shard_distribution.txt):

```text
Shard shard1RS at shard1RS/localhost:27018
{
  data: '70KiB',
  docs: 520,
  chunks: 1,
  'estimated data per chunk': '70KiB',
  'estimated docs per chunk': 520
}
---
Shard shard2RS at shard2RS/localhost:27022
{
  data: '65KiB',
  docs: 480,
  chunks: 1,
  'estimated data per chunk': '65KiB',
  'estimated docs per chunk': 480
}
---
Totals
{
  data: '136KiB',
  docs: 1000,
  chunks: 2,
  'Shard shard1RS': [ '51.99 % data', '52 % docs in cluster', '139B avg obj size on shard' ],
  'Shard shard2RS': [ '48 % data', '48 % docs in cluster', '139B avg obj size on shard' ]
}
```

Full `sh.status()` output is saved in [evidence/cluster/sh_status.txt](evidence/cluster/sh_status.txt).

### 3.2 Component Explanations (D2)

1. **Why the backend connects to `mongos` rather than a shard directly:**  
   `mongos` is the cluster's query router. It consults the config server metadata to route reads and writes to the exact shard(s) owning a given `studentId` hash range, merges scatter-gather results (such as paginated name searches), and presents a unified database view. Connecting directly to a shard bypasses routing metadata, returns incomplete data (only that shard's subset), and can expose orphaned documents during chunk migrations.
2. **Role of the config server replica set (`cfgRS`):**  
   `cfgRS` stores the authoritative cluster metadata: registered shards, sharded databases/collections, shard key definitions, and chunk-to-shard range mappings. Running it as a 3-member replica set ensures metadata durability and quorum-based availability so `mongos` routers can always resolve routing tables.
3. **Why one-member shard replica sets do not provide high availability:**  
   Each shard (`shard1RS`, `shard2RS`) has only one voting data-bearing node. If that single `mongod` process stops or fails, there is no secondary member to elect as a new `PRIMARY`, making all chunks owned by that shard unavailable until the node recovers. Production shards require at least three replica-set members for automatic failover.

---

## 4. Backend REST API & Sample Request/Response JSON

Implemented in [backend/app/main.py](backend/app/main.py), [backend/app/routes/students.py](backend/app/routes/students.py), [backend/app/schemas.py](backend/app/schemas.py), and [backend/app/database.py](backend/app/database.py) using `pymongo.AsyncMongoClient`.

| Method | Endpoint | Purpose | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/api/health` | API & `mongos` connectivity check | `200`, `503` |
| `GET` | `/api/students` | List students (`search`, `department`, `page`, `limit`) | `200`, `503` |
| `GET` | `/api/students/{studentId}` | Retrieve single student | `200`, `400`, `404`, `503` |
| `POST` | `/api/students` | Create student (unique `studentId`) | `201`, `400`, `409`, `503` |
| `PUT` | `/api/students/{studentId}` | Update editable fields | `200`, `400`, `404`, `503` |
| `DELETE` | `/api/students/{studentId}` | Delete student | `200`, `400`, `404`, `503` |

### Sample Request & Response Payloads

**`GET /api/health` (`200 OK`)**
```json
{
  "status": "ok",
  "api": "running",
  "mongodb": "connected"
}
```

**`POST /api/students` (`201 Created`)**
```json
// Request
{
  "studentId": 1001,
  "name": "Ali Khan",
  "department": "CS",
  "semester": 5,
  "email": "ali@example.edu",
  "cgpa": 3.45
}

// Response
{
  "name": "Ali Khan",
  "department": "CS",
  "semester": 5,
  "email": "ali@example.edu",
  "cgpa": 3.45,
  "studentId": 1001
}
```

**`GET /api/students?search=Ali&department=CS&page=1&limit=10` (`200 OK`)**
```json
{
  "data": [
    {
      "name": "Ali Khan",
      "department": "CS",
      "semester": 5,
      "email": "ali@example.edu",
      "cgpa": 3.45,
      "studentId": 1001
    }
  ],
  "pagination": {
    "total": 1,
    "page": 1,
    "limit": 10,
    "totalPages": 1
  }
}
```

**`PUT /api/students/1001` (`200 OK`)**
```json
// Request
{
  "department": "SE",
  "cgpa": 3.85
}

// Response
{
  "name": "Ali Khan",
  "department": "SE",
  "semester": 5,
  "email": "ali@example.edu",
  "cgpa": 3.85,
  "studentId": 1001
}
```

**`DELETE /api/students/1001` (`200 OK`)**
```json
{
  "message": "Student 1001 deleted successfully",
  "studentId": 1001
}
```

---

## 5. End-to-End Test Results (Part D1)

Executed via [tests/test_api.py](tests/test_api.py); full JSON output saved in [evidence/test_results.json](evidence/test_results.json).

| ID | Test Case | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- |
| D1-1 | Create a valid student (`studentId` 1001) | HTTP 201 Created and persisted in `UniversityDB.students` | HTTP 201; `GET /api/students/1001` returned `'Ali Khan'` | PASS |
| D1-2 | Create a duplicate `studentId` (1001) | HTTP 409 Conflict | HTTP 409: Student with `studentId` 1001 already exists | PASS |
| D1-3 | Search by name (`'Ali'`) and filter by department (`'CS'`) | HTTP 200 with matching student records including 1001 | HTTP 200; matched 1 record(s), `studentIds=[1001]` | PASS |
| D1-4 | Retrieve student by `studentId` (1001) | HTTP 200 with student 1001 document | HTTP 200; returned `studentId=1001` | PASS |
| D1-5 | Update department (`'SE'`) and CGPA (`3.85`) for student 1001 | HTTP 200 and persisted values verified via GET | HTTP 200; persisted `department='SE'`, `cgpa=3.85` | PASS |
| D1-6 | Submit invalid semester (`9`) and invalid CGPA (`4.5`) | HTTP 400 Bad Request with field validation errors | HTTP 400; Validation failed (2 field error(s)) | PASS |
| D1-7 | Delete student 1001 and verify removal | HTTP 200 OK and subsequent GET returns 404 | HTTP 200: Student 1001 deleted successfully; subsequent GET returned HTTP 404 | PASS |
| D1-8 | Request non-existent student (`999999`) | HTTP 404 Not Found | HTTP 404: Student with `studentId` 999999 not found | PASS |
| D1-9 | Stop `mongos`, verify graceful error handling, restore `mongos`, verify recovery | HTTP 503 sanitized JSON while down; HTTP 200 after restore | While stopped: `/api/health=503`, `/api/students=503` (`Database service is temporarily unavailable. Please try again later.`). After restore: `/api/health=200`, `/api/students=200`. | PASS |

---

## 6. Frontend UI & Screenshots

The plain HTML/CSS/JS application ([frontend/index.html](frontend/index.html), [frontend/styles.css](frontend/styles.css), [frontend/app.js](frontend/app.js)) is served at `http://127.0.0.1:8080`.

> **Note on browser screenshots:** Automated Chrome DevTools capture could not run because remote debugging (`DevToolsActivePort`) was not enabled in Chrome on this host. Open `http://127.0.0.1:8080` in your browser to capture and attach screenshots for:
> 1. Initial list & API/MongoDB health badge
> 2. Create Student modal & newly added record
> 3. Read / View Student details modal
> 4. Edit Student modal & updated row
> 5. Delete Confirmation dialog & post-delete table
