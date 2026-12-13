# Assignment 3 — MongoDB Sharded Cluster & Full-Stack CRUD Application

Self-managed 6-node MongoDB sharded cluster running on Docker (`default` context), paired with an asynchronous Python/FastAPI REST API and a plain HTML/CSS/JS CRUD frontend.

## Directory Structure

```text
advanced_db_assignment/
├── cluster/          # Docker Compose and idempotent sharded cluster initialization
├── backend/          # Python/FastAPI REST API connected to mongos
├── frontend/         # Plain HTML/CSS/JS CRUD web application
├── tests/            # End-to-end API and mongos failover verification script
├── evidence/         # Captured cluster outputs, test results, and UI screenshots
├── REPORT.md         # Complete assignment report with architecture, outputs, and test table
└── README.md
```

## Quick Start

1. **Start and initialize the MongoDB sharded cluster:**
   ```bash
   bash cluster/init-cluster.sh
   ```
2. **Start the FastAPI backend:**
   See [backend/README.md](backend/README.md).
3. **Start the frontend:**
   See [frontend/README.md](frontend/README.md).

