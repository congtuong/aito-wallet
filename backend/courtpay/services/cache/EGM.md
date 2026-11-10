# courtpay/services/cache

## Overview

The caching backend abstraction. A `CacheService` Protocol defines the
surface (`get`, `set`, `delete`, `clear_pattern`); two implementations
satisfy it — an in-memory one for tests and a Redis one for production. The
package deliberately has no `__init__.py` re-exports: consumers import the
concrete class or the protocol from `courtpay.services.cache.service`
directly.

## Interface

- `CacheService` — `Protocol` for all caching backends (Dependency
  Inversion). Methods: `get(key)`, `set(key, value, expire=None)`,
  `delete(key)`, `clear_pattern(pattern)`.
- `InMemoryCacheService` — Zero-dependency, thread-safe in-memory cache for
  unit/integration testing.
- `RedisCacheService` — Concrete backend over `redis.asyncio`.
  - `strict=True` turns a backend outage into a `CacheUnavailableError`
    instead of a silent no-op.
- `CacheUnavailableError(RuntimeError)` — raised by a strict cache when the
  backend cannot be reached.

## Invariants

- **Lenient vs strict is a deliberate choice per call site.** A lenient
  cache turns an outage into a silent no-op, which is fine for a cache but
  *not* for a rate limiter: the control would disappear exactly when the
  system is under stress. Strict callers get `CacheUnavailableError` and
  fail closed.
- **Values are JSON-serialized.** `set` serializes and `get` deserializes,
  so a value written by the Redis implementation is readable by the
  in-memory one and vice versa. The persisted format is a JSON list of
  epoch-seconds floats for the sliding-window counters.
- `expire` is expressed in seconds and is optional; without it the entry
  does not expire.
- The interface is async end to end — every method is a coroutine.

## Side Effects

- `RedisCacheService` opens TCP connections to `settings.REDIS_HOST` /
  `settings.REDIS_PORT` and reads/writes keys there.
- `clear_pattern` issues a key-scan plus delete, which is O(keyspace) on
  Redis.
- `InMemoryCacheService` mutates process-local memory only.

## Verification

- Run: `cd backend && uv run pytest`
