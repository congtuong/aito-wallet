# Deploy

Production never compiles on the server: images are built in CI and pulled.

## Images

Push to `main` runs `.github/workflows/production.yml`: build `backend`, `mcp`,
`agents`, `nginx`, `frontend` for `linux/amd64`, push
`congtuong/courtpay-<service>:<commit-sha>` and `:latest`, then deploy over
Cloudflare Access.

Manual fallback: `./scripts/build_and_push.sh` pushes `:latest` only.

## Server

- Compose file: `docker-compose.prod.yml` (explicit subnets
  `COURTPAY_INTERNAL_SUBNET` / `COURTPAY_DEFAULT_SUBNET`).
- `.env` must set `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_AGENTS_URL`, JWT secrets,
  `PROXY_AUTH_TOKEN`, DB credentials matching `DATABASE_URL`, SMTP and Telegram
  settings. The frontend entrypoint rewrites baked placeholders at container
  start.
- Data lives outside the compose checkout: `${PROD_PATH}/data/db` and
  `${PROD_PATH}/data/qdrant`. A stale project network with a colliding subnet
  must be removed once (`docker network rm courtpay_default courtpay_internal`).

## Deploy / rollback

```bash
export PROD_PATH=...
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d --no-build --wait
docker compose -f docker-compose.prod.yml exec -T backend uv run python scripts/setup_db.py
```

Rollback is the same sequence pinned to the previous immutable SHA.

## Required repository secrets

`DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, `CLOUDFLARED_SSH_HOST`,
`CLOUDFLARED_SSH_USER`, `CLOUDFLARED_SSH_PASSWORD`, `PROD_PATH`,
`PROD_ENV_FILE`. The old direct-SSH secrets are no longer read.

## Worker

The `worker` service must run in production or notifications stay queued. It
shares `.env` and the database with the backend (see
[../domain/notifications.md](../domain/notifications.md)).
