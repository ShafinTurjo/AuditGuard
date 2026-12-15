# Autonomous Financial Compliance & Audit Copilot — Phase 1 (complete)

FastAPI + SQLAlchemy 2.x + PostgreSQL/pgvector backend, React + TypeScript frontend.
Implements SRS v1.0 Phase 1 (schema, login/RBAC, ingestion, basic dashboard) plus working Phase 2 starter
rules, and Phase 4/5 scaffolds.

## Run
```bash
cp .env.example .env            # set SECRET_KEY and FIELD_ENCRYPTION_KEY (commands inside)
docker compose up --build
docker compose exec backend python -m app.seed    # prints a random demo password once (or set SEED_PASSWORD)
```
Frontend http://localhost:3000 · API docs http://localhost:8000/docs
Demo users: admin@ / officer@ / auditor@ / staff@ / exec@company.com

## Test (no Postgres needed — SQLite)
```bash
cd backend && pip install -r requirements.txt && python -m pytest -q     # 25 tests
cd frontend && npm install && npm run build
```

## Endpoints (prefix /api/v1)
auth/login, auth/me · users · departments, employees · ingest/transactions (CSV/XLSX), ingest/transactions/json,
ingest/invoices · transactions · invoices · vendors (+ /match fuzzy) · findings (+ comments) · scans ·
dashboard/summary · audit-log, audit-log/verify

## Notes
- Production schema: `alembic upgrade head` (runs in the container). 0001 is a baseline snapshot; make every later change with
  `alembic revision --autogenerate`.
- Not yet built (later phases): RAG knowledge base, LLM agent loop, Celery batch scans, reports export, SSO.
