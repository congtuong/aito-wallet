# CourtPay: Badminton Fee Management

CourtPay is a multi-tenant badminton group finance app for tracking expenses, member balances, payments, transfers, settlements, recurring costs, ghost-member share access, notifications, and AI-assisted workflows.

## Documentation
- [DEVELOPMENT.md](./DEVELOPMENT.md) — local setup and developer workflow
- [PLAN.md](./PLAN.md) — current architecture and service topology
- [AGENTS.md](./AGENTS.md) — repo guidance for AI coding agents
- [TUTORIAL.md](./TUTORIAL.md) — end-user guide

## Key Features
- Multi-tenant groups with invite-code join flow
- Ghost members with PIN-based share portal access
- Quick sign-up path from the ghost dashboard to a full account
- Cash outs with equal/custom/percentage splits
- Manual payments, payment review, and webhook-driven payment ingestion
- Transfers and settlement flows for balancing debts between members
- Recurring cash outs and recurring runner coverage
- Tenant and global notifications with action handling
- Bank configuration, bank-list support, and QR/bank transfer flows
- AI/copilot integration via dedicated `agents` and `mcp` services

## Local Quick Start
### Prerequisites
- Docker & Docker Compose
- Python 3.13 with `uv`
- Bun / Node.js 22+

### Start the full stack
```bash
cp .env.example .env
docker compose up -d
```

### Local URLs
- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- Agent service: `http://localhost:8001`
- MCP service: `http://localhost:8002`
- Nginx entrypoint: [http://localhost](http://localhost)

## Project Layout
- `frontend/` — Next.js 16 app
- `backend/` — FastAPI API and backend tests
- `agents/` — agent runtime service
- `mcp/` — MCP integration service
- `nginx/` — reverse proxy config

## Validation
- Backend tests: `cd backend && uv run pytest`
- Frontend tests: `cd frontend && bun test`
- Frontend lint: `cd frontend && bun run lint`

Built with FastAPI, Next.js, PostgreSQL, and Docker Compose.
