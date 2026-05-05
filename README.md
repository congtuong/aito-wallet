# CourtPay: Badminton Fee Management

SaaS-scale group expense management for badminton groups (and beyond). Multi-tenant architecture with ghost members, multiple payment sources, flexible expense splitting, peer-to-peer transfers, and AI-powered assistance.

## 📖 Documentation & Tutorials

- **[TUTORIAL.md](./TUTORIAL.md)**: Official User Guide — How to use CourtPay to manage your group.
- **[DEVELOPMENT.md](./DEVELOPMENT.md)**: Developer Guide — How to run, test, and contribute to the project.
- **[PLAN.md](./PLAN.md)**: Technical architecture, database schema, and API documentation.
- **[AGENTS.md](./AGENTS.md)**: Instructions for AI coding assistants working on this repo.

## 🚀 Quick Start

### 1. Requirements
- Docker & Docker Compose
- Python 3.13 (`uv`)
- Node.js 22+ (`bun`)

### 2. Setup
```bash
cp .env.example .env
docker compose up -d
```

- **Frontend**: [http://localhost:3000](http://localhost:3000)
- **Backend**: [http://localhost:8000/docs](http://localhost:8000/docs)

## ✨ Key Features
- **Multi-tenancy**: Isolated groups with unique invite codes.
- **Flexible Splitting**: Equal, custom, or percentage-based.
- **Ghost Members**: Track debts for players without accounts.
- **AI Copilot**: Natural language expense logging and receipt scanning.
- **Automated Payments**: SePay integration for bank transfer auto-matching.
- **Audit Trail**: Every change is logged and reversible.

---

Built with **FastAPI**, **Next.js**, and **PostgreSQL**.
