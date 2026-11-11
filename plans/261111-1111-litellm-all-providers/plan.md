---
title: "Support every LiteLLM chat provider with per-user BYOK configuration"
description: "Replace the four-provider BYOK form with a provider catalog and a generic LiteLLM adapter, so users can configure any chat-capable LiteLLM provider (API-key or provider-specific credentials) without shipping a new frontend build for each provider."
type: feature
priority: P1
effort: 4-6d
status: in-progress
created: 2026-11-11
branch: main
tags: [agents, llm, byok, litellm, frontend, settings, security]
---

# Support all LiteLLM chat providers through BYOK

## Outcome

A user opens **Settings → AI**, searches LiteLLM's chat-capable provider
catalog, picks a provider, fills the fields that provider needs, and saves.
The assistant then uses that provider/model/key for web chat, CopilotKit
(AGUI), and Telegram. No deployment-wide LLM key is used.

The frontend no longer contains a hardcoded four-provider list. The backend
owns the provider catalog and the provider-specific field contract.

## Constraints

- **Chat is BYOK-only.** No global environment LLM fallback. The existing
  memory embedding credential is separate and remains opt-in.
- **One active LLM configuration per user.** Switching provider replaces the
  previous one; this preserves the current UX and avoids ambiguous selection.
- **Secrets are encrypted at rest.** Provider-specific secret fields (API key,
  AWS secret, service-account JSON) go into one encrypted credentials blob.
  Non-secret connection fields (base URL, region, deployment, API version) may
  be stored as JSONB.
- **No arbitrary outbound URLs.** Custom `api_base` hosts must be HTTPS and
  pass an allowlist/private-IP guard. Local providers such as Ollama need an
  explicit admin allowlist entry.
- **Provider catalog must be filtered to chat-capable providers.** LiteLLM
  1.103.0 exposes 158 provider entries, but many are embeddings, audio, OCR,
  rerankers, aliases, or image/video services.
- **Existing four providers and their saved keys must keep working.**
- **The model ID is user-visible and stored.** Free text with suggestions is
  required because LiteLLM's model catalog is large and changes frequently.
- **No provider-specific frontend code.** The form is rendered from backend
  metadata.

## Non-goals

- Exposing embedding/audio/image/OCR/reranker providers in the chat picker.
- Hosting or proxying provider traffic through our servers beyond the existing
  agent call.
- Automatic provider/model discovery by spending a test request on every page
  load.
- Multi-config per user (saved profiles for several providers). One active
  configuration in v1.
- Supporting OAuth-only providers that cannot accept a credential payload
  (e.g. interactive Google ADC) in the first cut. They may appear disabled
  with a clear reason.
- Replacing the MCP tool layer or memory layer.

## Acceptance criteria

1. `GET /api/llm/providers` returns chat-capable providers with `id`, label,
   model prefix/default, required/optional fields, auth mode, and docs URL.
2. The catalog includes the current six (`openai`, `azure`, `gemini`,
   `anthropic`, `openrouter`, `zai`) plus representative API-key providers
   such as `xai`, `deepseek`, `groq`, `mistral`, `together_ai`, and
   `fireworks_ai`.
3. `GET /api/llm/providers/{id}/models?q=` returns a capped, searchable
   suggestion list; users can still save a model ID that is not suggested.
4. `PUT /api/llm/config` validates the provider contract, encrypts secret
   fields, stores the model and non-secret config, and returns a masked view.
5. A missing required field returns a field-level 422. An invalid key/base URL
   returns a clear error without persisting the config.
6. The agent factory resolves the active config and builds a generic
   `LiteLLM` model with the configured provider prefix, model, key, and
   connection fields.
7. Web chat, AGUI/CopilotKit, and Telegram all use the same resolved config.
8. A user with no config gets the existing “Add your own provider key” error;
   no environment key is read.
9. Existing Gemini/OpenAI/Anthropic/OpenRouter saved rows still resolve.
10. Frontend tests cover dynamic field rendering for three shapes:
    API-key only, Azure-style (endpoint/deployment/version), and
    OpenAI-compatible custom base URL.
11. Backend tests cover catalog filtering, validation, encryption, generic
    adapter construction, migration/backfill, and the no-fallback invariant.
12. `agents` tests, frontend typecheck/tests, and a live save → agent model
    construction smoke test pass.

## Evidence — current state

| Fact | Evidence |
|---|---|
| Backend registry has six providers | `register_provider` decorators: `openai`, `azure`, `gemini`, `anthropic`, `openrouter`, `zai` |
| Frontend exposes four | `AIProvider` union and `AiSettingsForm` options omit `azure` and `zai` |
| API whitelist has four | `routers/api_keys.py` `valid_providers` |
| Key storage is provider + one encrypted key | `user_api_keys` has `user_id`, `provider`, `encrypted_key`; no model/config |
| Resolution is one active key | `resolve_user_llm` selects the latest row and returns provider/model/key |
| Model creation is provider-specific | Each provider class builds its own Agno model; only Azure uses LiteLLM |
| LiteLLM supports far more | LiteLLM 1.103.0: 158 provider entries, 99 entries in `models_by_provider` |
| Model IDs differ by provider | OpenAI `gpt-4o`, Azure `azure/<deployment>`, Gemini `gemini-2.0-flash`, Bedrock/Vertex use provider-specific IDs |
| Auth differs by provider | API key, Azure endpoint/version, AWS region/keys, GCP credentials, Ollama base URL |

## Engineering standards

### SOLID mapping

| Principle | Application |
|---|---|
| **Single responsibility** | Catalog metadata, field validation, encrypted credential storage, base-URL safety, model construction, and HTTP transport are separate modules. |
| **Open/closed** | Adding a provider is a catalog/override entry, not an edit to the resolver, API handler, or frontend form. |
| **Liskov substitution** | Every provider spec satisfies the same `ProviderSpec` contract; every model factory result is a valid Agno model. Provider-specific behavior stays in validated config, not ad hoc branches in callers. |
| **Interface segregation** | Narrow ports: `ProviderCatalog`, `CredentialVault`, `ConfigStore`, `ModelFactory`, `BaseUrlGuard`. No caller receives a god-object service. |
| **Dependency inversion** | Domain/application code depends on protocols; LiteLLM, SQLAlchemy, Fernet encryption, and DNS resolution are injected adapters in the composition root. |

### Module boundaries

| Module | Responsibility | Must not know about |
|---|---|---|
| `llm/domain.py` | `ProviderSpec`, `ProviderField`, `UserLLMConfig`, domain errors | FastAPI, SQLAlchemy, LiteLLM |
| `llm/catalog.py` | Build/filter/validate the chat-provider catalog | HTTP, database, encryption |
| `llm/validation.py` | Validate a submitted provider config against its spec | SQLAlchemy, FastAPI response objects |
| `llm/security.py` | `BaseUrlGuard` (HTTPS, private IP/DNS checks, allowlist) | Provider-specific model logic |
| `llm/credentials.py` | Encrypt/decrypt a secret JSON blob | HTTP, provider transport |
| `llm/model_factory.py` | Normalize model IDs and build the Agno/LiteLLM model | HTTP, database |
| `llm/resolver.py` | Resolve the active config for a user | Route handlers |
| `llm/adapters/sqlalchemy_store.py` | Persist/read config rows | Domain rules |
| `llm/adapters/litellm_adapter.py` | Thin LiteLLM construction adapter | API schemas |
| `routers/llm_config.py` | HTTP contract, status codes, dependency wiring | Provider-specific branches |

Dependency direction:

```mermaid
flowchart LR
  API[routers/llm_config] --> APP[application services]
  APP --> DOMAIN[llm/domain + ports]
  APP --> SEC[security + validation]
  APP --> PORTS[CredentialVault / ConfigStore / ModelFactory]
  PORTS --> INFRA[LiteLLM / SQLAlchemy / Fernet / DNS]
```

### TDD contract

Every phase follows **red → green → refactor**:

1. Write the failing test for the next public behavior.
2. Implement only enough to pass it.
3. Refactor while keeping tests green; no speculative abstraction.

Rules:

- Domain and validation tests are pure and fast; no network, database, or real encryption key.
- Infrastructure tests use fakes/adapters for LiteLLM, SQLAlchemy, Fernet, and DNS. A fake provider must be able to fail with a provider-shaped error.
- Provider behavior is parameterized over catalog entries: every exposed provider must satisfy the same contract (required fields declared, model ID normalizes, adapter builds).
- Contract tests pin the **no global key fallback** invariant.
- API tests use a real test database and assert the REST envelope, field-level 422s, masking, and cache invalidation.
- Frontend tests render the form from fixture catalog specs, not from hardcoded provider names. No frontend test should import a provider list.
- A phase is not done until its red tests exist in the repository and the full suite is green.

Test map:

| Test file | Layer | Cases |
|---|---|---|
| `tests/llm/test_catalog.py` | unit | chat filter, alias hiding, every ID exists in LiteLLM, override fields, stable ordering |
| `tests/llm/test_validation.py` | unit | required/optional/secret fields, unknown keys, URL/JSON errors, model validation |
| `tests/llm/test_security.py` | unit | HTTPS enforcement, private/link-local/loopback rejection, DNS rebinding, allowlist |
| `tests/llm/test_model_factory.py` | unit | prefix normalization, Azure deployment, custom base URL, provider kwargs whitelist |
| `tests/llm/test_resolver.py` | integration | legacy row, new encrypted blob, single active row, missing key error, no env fallback |
| `tests/llm/test_config_api.py` | integration | CRUD, masking, 422 field errors, compatibility `/api/keys`, cache invalidation |
| `tests/llm/test_migration.py` | integration | backfill, duplicate cleanup, unique active index |
| `frontend/.../AiSettingsForm.test.tsx` | frontend | dynamic fields for three shapes, submit payload, 422, masked secret, provider switch |
| `frontend/.../llm-settings-api.test.ts` | frontend | catalog/config client contracts, error envelope |

## Design

### Provider catalog

Create `agents/courtpay_agents/agent/llm/catalog.py`.

- Source list from `litellm.provider_list` / `litellm.models_by_provider`, but
  expose only an explicit `CHAT_PROVIDER_IDS` set. The set is the source of
  truth for which entries are chat-capable and configurable.
- Aliases and non-chat families stay hidden (`openai_like`,
  `custom_openai` is exposed only as the explicit “Custom OpenAI-compatible”
  option, text-completion/audio/embedding/OCR providers are excluded).
- Per-provider overrides add:
  - display label
  - model prefix / default model
  - auth mode (`api_key`, `azure`, `aws`, `gcp_service_account`,
    `no_auth_local`, `custom_openai`)
  - required/optional fields with types and secret flags
  - docs URL
  - capability flags (`chat`, `supports_model_list`)
- The catalog is built once and cached. A test asserts every `CHAT_PROVIDER_IDS`
  entry exists in the installed LiteLLM provider list, so upgrades fail loudly
  instead of silently dropping a provider.

Suggested field shapes:

```python
class ProviderField(BaseModel):
    name: str
    label: str
    kind: Literal["text", "password", "url", "json", "select"]
    required: bool = False
    secret: bool = False
    placeholder: str | None = None
    default: str | None = None
    options: list[str] | None = None
    help: str | None = None

class ProviderSpec(BaseModel):
    id: str
    label: str
    model_prefix: str | None
    default_model: str | None
    auth_mode: str
    fields: list[ProviderField]
    docs_url: str | None
    hidden: bool = False
```

### Storage

Extend `user_api_keys` (shared table in backend and agents models):

```sql
ALTER TABLE user_api_keys ADD COLUMN model varchar;
ALTER TABLE user_api_keys ADD COLUMN config jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE user_api_keys ADD COLUMN encrypted_credentials text;
```

- `encrypted_credentials` stores an encrypted JSON object:
  `{"api_key": "...", "aws_secret_access_key": "...", "service_account_json": "..."}`.
- `encrypted_key` remains readable as a legacy single-key blob. New writes go
  to `encrypted_credentials`; a follow-up cleanup can drop `encrypted_key`.
- `config` stores non-secret values: `api_base`, `api_version`,
  `deployment`, `region`, `project`, `location`, headers, etc.
- A migration keeps the newest row per user and adds a unique index on
  `user_id` (one active configuration). Existing duplicate rows are reduced
  deterministically by `created_at DESC, id DESC`.
- The backend and agents models must both reflect the new columns; the backend
  owns the Alembic migration.

### Generic LiteLLM adapter

Create `agents/courtpay_agents/agent/llm/adapter.py`.

```python
def build_model(config: UserLLMConfig) -> LiteLLM:
    return LiteLLM(
        id=normalise_model_id(config.provider, config.model),
        api_key=config.credentials.get("api_key"),
        api_base=config.config.get("api_base"),
        api_version=config.config.get("api_version"),
        # provider-specific kwargs are passed from validated config
        **config.extra_kwargs,
    )
```

- `normalise_model_id`: use the provider's prefix unless the stored model
  already carries one; Azure keeps `azure/<deployment>`; custom OpenAI uses the
  user model as-is.
- One adapter replaces the six native provider classes for chat. Keep the
  registry/decorator only if it is still used by tests or external callers;
  otherwise delete it rather than keeping two model-construction paths.
- Validate provider/model before building; never interpolate unvalidated model
  strings into provider prefixes.
- Provider-specific extras are passed only from the catalog whitelist, never
  from arbitrary user JSON.

### API surface

New router `agents/courtpay_agents/routers/llm_config.py`:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/llm/providers` | Chat-capable provider catalog + field contracts |
| GET | `/api/llm/providers/{id}/models` | Searchable model suggestions, capped (e.g. 50) |
| GET | `/api/llm/config` | Active config, masked; no secret values |
| PUT | `/api/llm/config` | Validate, encrypt, upsert active config |
| DELETE | `/api/llm/config` | Remove active config and invalidate cached agents |
| POST | `/api/llm/config/test` | Optional connection test with a timeout |

Keep `/api/keys` as a compatibility shim for one release: map the old
`{provider, api_key}` payload to the new config and return the old shape.

Response rules:

- Never return a secret. `masked_key` and `configured_fields` only.
- 422 includes field errors keyed by provider field name.
- 400/401 from a provider test is surfaced as a safe message; provider response
  bodies are not reflected verbatim if they may contain secrets.

### Resolution and caching

Update `UserLLMConfig` to:

```python
@dataclass(frozen=True)
class UserLLMConfig:
    provider: str
    model: str
    credentials: dict[str, str]       # decrypted secrets
    config: dict[str, str]            # non-secret connection fields
    fingerprint: str                  # hash of provider/model/config/credential ids
```

- `resolve_user_llm` returns the active row, decrypts credentials, and validates
  the provider still exists in the catalog.
- `create_agent` builds the generic adapter.
- AGUI cache key includes `fingerprint`; saving/deleting a config invalidates
  that user's cached agents immediately.
- Chat and Telegram already pass a user id; keep that contract.

### Frontend

Replace `AiSettingsForm`'s hardcoded Select with a catalog-driven form:

- `lib/api/llm-settings.ts`:
  - `getProviders()`, `getModels(provider, query)`, `getConfig()`,
    `saveConfig()`, `deleteConfig()`, `testConfig()`.
- Provider picker: searchable command/select, grouped by auth mode; show
  disabled entries only if a reason is supplied by the catalog.
- Dynamic fields:
  - text/url/password/json/select from `ProviderField`
  - secret fields masked after save; “Replace secret” flow
  - model combobox with server suggestions and free-text fallback
  - base URL field only when `auth_mode` requires it
- Validation before submit; show field-level errors from 422.
- Summary card: active provider, model, masked credential status, “Test” and
  “Remove”.
- Keep current copy: no shared key; deleting turns the assistant off until a
  new key is saved.
- Remove the `AIProvider` union and hardcoded options; provider IDs are strings
  from the catalog.
- Update en/vi dictionaries for dynamic field labels only where a provider
  does not supply its own label; catalog labels are English for v1.

### Security

- Encrypt every secret field in one blob. Do not store AWS secret keys or
  service-account JSON in plaintext `config`.
- SSRF guard for `api_base`:
  - require `https` for remote providers
  - reject localhost/private/link-local/reserved IPs and non-default ports
    unless the host is in `LLM_ALLOWED_BASE_URL_HOSTS`
  - resolve DNS and reject rebinding; use a short connect timeout
  - allow `http://host.docker.internal:11434` only for an admin-allowlisted
    `ollama` entry
- Provider/model allowlist from the catalog; no arbitrary `**kwargs` passthrough.
- Redact credentials in logs and error envelopes.
- Rate-limit config writes/tests per user.
- Do not run a real completion on page load; only on explicit “Test”.

## Phases (TDD)

### Phase 0 — Contracts first (red)

- Define protocols and domain types in `llm/domain.py` (no implementation).
- Add failing tests for the public contracts: catalog lookup, config validation,
  model construction, base-URL guard, and resolver.
- Freeze the API schemas in tests before writing handlers.
- DoD: tests fail for the intended reason; no production behavior changed.

### Phase 1 — Provider catalog and validation

**Red:** `test_catalog.py`, `test_validation.py` covering:
- chat-only filtering, aliases hidden, every `CHAT_PROVIDER_IDS` entry exists
- current six providers plus representative API-key providers
- required/secret fields, unknown fields rejected, model prefix rules
- field error shape used by the API

**Green:** `llm/catalog.py`, `llm/validation.py`, schema dataclasses.

**Refactor:** per-provider overrides only; no `if provider == ...` in resolver/API.

**DoD:** catalog tests pass; adding a provider requires one catalog entry only.

### Phase 2 — Base-URL security

**Red:** `test_security.py` for HTTPS, loopback, private/link-local/reserved IPs,
DNS rebinding, allowlisted local hosts, port rules.

**Green:** `BaseUrlGuard` with injected resolver and allowlist.

**Refactor:** guard is a dependency of config validation, not a global.

**DoD:** no config can be persisted with an unsafe URL; Ollama works only via
an explicit allowlist entry.

### Phase 3 — Storage, migration, credentials

**Red:** migration/backfill tests and `test_credentials.py`:
- legacy `encrypted_key` still resolves
- new encrypted JSON blob round-trips
- duplicate rows collapse to the newest active row
- unique active constraint
- wrong encryption key fails safely

**Green:** model columns, Alembic migration, `CredentialVault`, SQLAlchemy store.

**Refactor:** store exposes only `ConfigStore` protocol; router never queries
SQLAlchemy directly.

**DoD:** migration runs on a copy of the current DB; old keys still work.

### Phase 4 — Generic model factory and resolver

**Red:** `test_model_factory.py`, `test_resolver.py`:
- provider-prefixed model IDs, Azure deployment, custom base URL
- provider kwargs are whitelisted
- active config resolution, missing key error, no environment fallback
- fingerprint changes when provider/model/config changes

**Green:** `model_factory.py`, `resolver.py`, LiteLLM adapter.

**Refactor:** delete native provider classes and duplicate construction paths;
keep a compatibility mapping only if an external caller still needs it.

**DoD:** all providers build through one adapter; one adapter test per auth shape
(API key, Azure, custom base URL) passes.

### Phase 5 — API

**Red:** `test_config_api.py`:
- providers/models/config CRUD
- masked response, field-level 422, cache invalidation
- compatibility `/api/keys`
- no secret in logs/response
- test endpoint timeout/redaction

**Green:** `routers/llm_config.py` with injected services; compatibility shim.

**Refactor:** handlers validate HTTP concerns only; no provider logic.

**DoD:** API contract tests pass; OpenAPI contains no secret field in responses.

### Phase 6 — Frontend

**Red:** fixture-driven component tests:
- three provider shapes render the right fields
- provider switch replaces the config payload
- model suggestions + free text
- 422 maps to field errors
- masked secret replacement, delete, test states
- no hardcoded provider list imported in components

**Green:** `llm-settings-api.ts`, catalog types, dynamic form, summary card.

**Refactor:** field renderer is a strategy per `field.kind`, not a growing
conditional block.

**DoD:** typecheck and frontend suite pass; a11y labels and keyboard flow
covered by tests.

### Phase 7 — Verification and rollout

- Live save → chat smoke for web, AGUI, and Telegram.
- Verify no environment key is read; missing config yields the documented error.
- Migration dry run on a DB copy.
- Full agents/backend/frontend suites.
- Deploy behind a catalog flag; remove after one release.

## Risks

- **Scope explosion.** “All providers” includes non-chat families and OAuth
  providers. The `CHAT_PROVIDER_IDS` allowlist is the boundary; do not claim
  support for entries that cannot accept a credential payload.
- **LiteLLM upgrades change provider IDs/models.** Pin the LiteLLM version and
  fail the catalog test when a configured ID disappears.
- **SSRF via custom base URLs.** This is the highest-risk part; ship the
  allowlist/private-IP guard before exposing custom URLs.
- **Credential shapes vary.** AWS/GCP providers need multi-field secrets;
  encrypt the whole blob, not just the API key.
- **One active config.** Users cannot keep two providers saved. This is
  intentional v1; adding multi-profile later requires an `is_active` column and
  UI selection.
- **Provider-specific model lists are incomplete.** Free-text model IDs with
  suggestions keep users unblocked when LiteLLM's catalog lags.

## Open questions

1. Should the catalog include every API-key chat provider, or start with a
   verified subset and mark the rest “experimental”?
2. Do we need multi-config per user, or is one active provider enough?
3. Are AWS Bedrock and Vertex AI in scope for v1, given their credential
   shapes and region/project fields?
4. Should the provider test endpoint make a real completion (cost) or only
   validate credentials/models where the provider offers a cheap endpoint?
5. Is an admin-managed base-URL allowlist acceptable for Ollama/custom
   gateways, or do we need per-tenant allowlists?


## Implementation progress

- Backend catalog: 47 verified chat providers, dynamic field contracts, alias
  filtering, model suggestions.
- Generic `LiteLLM` adapter and model-id normalization.
- Encrypted credential blob + portable JSON config columns, migration 043,
  one-active-config index.
- `/api/llm/providers`, `/api/llm/models`, `/api/llm/config` CRUD and legacy
  `/api/keys` compatibility.
- Frontend catalog-driven AI settings form, masked secret replacement,
  model suggestions, dynamic field kinds.
- Still open: expand the verified catalog, add the optional provider test
  endpoint, decide on multiple saved configs, and decide on OAuth-only
  providers (Bedrock/Vertex credential shapes are already modeled).
