# CourtPay Development Guide

This document is for developers who want to contribute to CourtPay or run it locally.

## 🛠️ Prerequisites
- **Docker & Docker Compose**: For PostgreSQL and running services in containers.
- **Python 3.13**: Managed via [uv](https://github.com/astral-sh/uv).
- **Node.js 22+**: Managed via [bun](https://bun.sh/).

## 🚀 Running the System Locally

### 1. Environment Setup
```bash
cp .env.example .env
# Update DATABASE_URL, JWT_SECRET, and SePay credentials if needed
```

### 2. Start Services
The easiest way to start everything is via Docker Compose:
```bash
docker compose up -d
```
- **Frontend**: [http://localhost:3000](http://localhost:3000)
- **Backend API**: [http://localhost:8000/docs](http://localhost:8000/docs)

### 3. Manual Development (No Docker)
If you prefer to run services individually:

**Backend:**
```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

**Frontend:**
```bash
cd frontend
bun install
bun run dev
```

## 🧪 Testing
- **Backend**: `cd backend && uv run pytest`
- **Frontend**: `cd frontend && bun test`

## 🏗️ Architecture
- **DDD (Domain-Driven Design)**: Logic is organized by domain in `backend/app/services/`.
- **FastAPI**: Modern, high-performance web framework for the backend.
- **Next.js 16**: App Router, TailwindCSS 4, and GSAP for a premium UI.
- **Multi-tenancy**: All data is scoped by `tenant_id`.

## 📜 Documentation
- [PLAN.md](./PLAN.md): Definitive architecture and schema.
- [AGENTS.md](./AGENTS.md): Instructions for AI assistants.
