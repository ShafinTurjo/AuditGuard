-- Runs once on first container start. Tables and the append-only audit triggers are created by
-- `alembic upgrade head` (triggers need the table to exist first).
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
