# Reservation assistant

[![Tests](https://github.com/tomsolisesp/ai-reservation-agent/actions/workflows/tests.yml/badge.svg?branch=codex%2Fportfolio-improvements-2026-12-07)](https://github.com/tomsolisesp/ai-reservation-agent/actions/workflows/tests.yml)

A Django reservation manager with a conversational tool-calling assistant. The assistant checks availability and proposes a creation or cancellation. A signed, user-bound confirmation valid for five minutes is required before the assistant changes a reservation.

## Run locally

```bash
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py test
python manage.py runserver
```

Log in through `/accounts/login/` (ordinary non-staff accounts are supported), then open `/assistant/`. Set `RESERVATION_LLM_URL` to a local OpenAI-compatible model server (default `http://127.0.0.1:18086`). Optional `RESERVATION_LLM_MODEL` and `RESERVATION_LLM_KEY` configure a chosen provider. No paid provider is enabled automatically. Missing service returns 503.

## API and guarantees

- `POST /api/agent/propose`: `{ "message": "..." }`; returns clarification, availability or signed proposal.
- `POST /api/agent/confirm`: `{ "confirmed": true, "confirmation_token": "..." }`.
- Existing `/api/reservas` endpoints require session authentication, CSRF and ownership; direct creation uses `Idempotency-Key`.
- Creation, update and cancellation share validation, transaction boundaries and audit events. Cancelled records remain in the database.
- PostgreSQL uses transaction-scoped advisory locks by mechanic to serialize conflicts across workers. SQLite uses a process-local lock and is only suitable for a single-process demo.

```mermaid
flowchart LR
 U[Authenticated user] --> L[LLM tool proposal]
 L --> V[Schema and availability checks]
 V --> C[Human confirmation]
 C --> S[Signed token and ownership]
 S --> T[Locked transaction]
 T --> D[Reservation and audit event]
```

## Public deployment preparation

A Dockerfile and PostgreSQL CI job are included. The Render blueprint sets `autoDeploy: false` and uses `/health/` for process health; blueprint synchronization can still trigger a deployment. Process health does not test database or model availability. Before deploying: set a unique `DJANGO_SECRET_KEY`, configure allowed hosts, TLS and database TLS settings (`DATABASE_SSL_REQUIRE=1` where required), migrate, create accounts and configure the model endpoint. On 2026-12-07, Render showed commit `c1babdde967a11a65e4b70996ab6aafb793655f2` successfully deployed after earlier database-host resolution failures. The public health and login routes returned 200, and unauthenticated assistant access redirected to login. The dashboard had no `RESERVATION_LLM_URL` configuration, so the deployed web app still needs a reachable model endpoint before its AI workflow can operate. The local model default is not a hosted model service. The current database has a different resource identifier from the failed connection, and initial migrations ran; continuity of historical records has not been verified. Do not infer data restoration from a successful deploy. Rate limiting, backup policy and load testing remain deployment work. The assistant does not execute arbitrary tools or database queries suggested by the model.

The original Spanish README is preserved under `docs/`; its claims about removed `Resource` and `Availability` models are superseded by the current mechanic-based schema. No real customer data is required for tests.

## Browser regression checks

Install `requirements-browser.txt`, run `python -m playwright install chromium`, then `python manage.py test reservas.browser_checks`. Chromium drives real Django session login, CSRF-protected requests, missing-field clarification, availability, create confirmation and cancellation confirmation. Only the model transport is replaced with controlled tool proposals; this browser check does not measure natural-language understanding. The normal suite separately checks ownership, replay behavior and concurrent writes, including PostgreSQL in CI.

Missing required fields produce a clarification with no confirmation token or database write. Send a complete revised request; conversation history is not implicitly reconstructed. A model can still misunderstand a request, so the displayed proposal must be checked before confirmation.
