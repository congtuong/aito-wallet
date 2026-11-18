# Services — binding rules

Domain rules live in `docs/domain/`; this file only covers how services are
allowed to depend on each other.

- Services are the source of truth; routers validate and delegate.
- **Cross-service calls go through a `port.py`, never a sibling service.**
  The port exposes just the needed capability and resolves the target service
  **by name** (`importlib.import_module`), not with a static import — a static
  `from courtpay.services.x.service import Y` registers a module edge and
  pulls the whole service onto the caller's import path (and breaks tests that
  patch the port).
- Reuse `shared.repository` and the activity logger instead of new DB plumbing;
  they flush, the request boundary commits.
