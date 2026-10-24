<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# App (Application Core)

## Purpose
Core FastAPI application package for CourtPay. It contains configuration, database wiring, auth helpers, ORM models, Pydantic schemas, routers, domain services, and shared infrastructure for tenant, finance, ghost-member, notification, settlement, and agent-session flows.

## Key Files
| File | Description |
|------|-------------|
| `main.py` | FastAPI app, lifespan table creation, CORS middleware, router inclusion, and `/health` endpoint |
| `config.py` | Environment-backed settings such as database, JWT, and CORS configuration |
| `database.py` | Async engine, session factory, and request-scoped DB dependency |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `auth/` | Password hashing and JWT helpers |
| `models/` | SQLAlchemy models including tenant finance, bank config, settlement, and agent entities |
| `routers/` | The routers that have no domain service yet: `auth.py` and the auth concerns it mounts (`oauth`, `password`, `profile`, `registration`) |
| `schemas/` | Pydantic request/response contracts |
| `services/` | Domain-oriented business logic |
| `shared/` | Shared repository, dependencies, and activity helpers |
| `tasks/` | Background/backend task modules such as the recurring runner |

## For AI Agents

### Working In This Directory
- `main.py` is the quickest way to see what the live backend exposes today.
- `main.py` imports each model *module* so all tables register with
  `Base.metadata`. The models package does not re-export the classes —
  a package that imports its own submodules, while those submodules import
  back into the package, is an import cycle. Import a model from the
  module that defines it.
- Keep routers thin and move business rules into `services/`.
- Tenant-scoped access control should go through shared dependencies rather than ad-hoc checks.
- Be aware that this app serves both public ghost routes and authenticated app routes.

### Testing Requirements
- New app-surface changes should usually touch both a router/schema test path and a service/domain test path.
- When changing dependencies or auth behavior, verify the relevant backend tests still cover token, tenant, and ghost access.

### Common Patterns
- **Router registration in `main.py`**
- **Async dependency injection with `Depends`**
- **Schema naming with `*Create`, `*Update`, `*Response`**
- **Domain services per bounded context**
- **Multi-tenant enforcement through dependency helpers**

## Dependencies

### Internal
- `../pyproject.toml` — runtime and test dependencies
- `./routers/AGENTS.md` — router-specific guidance
- `./services/AGENTS.md` — service-layer guidance
- `./models/AGENTS.md` — model-layer guidance
- `./schemas/AGENTS.md` — schema guidance
- `./shared/AGENTS.md` — shared infrastructure guidance

### External
- FastAPI
- SQLAlchemy
- pydantic-settings
- PyJWT

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
