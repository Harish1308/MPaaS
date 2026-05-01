# Architecture deep-dive

This document covers the *why* behind the design choices in MPaaS.

## 1. Why two engines (async + sync)?

The API is async-first — `AsyncSession` plus async drivers (`asyncpg`) keep the
event loop free during HTTP I/O. Celery workers, however, are not asyncio: they
run inside `prefork` worker processes that block on each task. Trying to run an
event loop *inside* a worker leads to subtle pool / connection bugs. The clean
pattern is two engines:

- `database_url` (`postgresql+asyncpg://…`) — used by FastAPI request handlers.
- `sync_database_url` (`postgresql+psycopg2://…`) — used by Celery tasks and
  Alembic.

Both point at the same database. Models inherit from a single declarative
`Base`, so schema is shared.

## 2. Queue topology

Two RabbitMQ queues, both bound 1:1 to a routing key:

| Queue           | Use                                | Worker concurrency |
| --------------- | ---------------------------------- | ------------------ |
| `high_priority` | UI-driven, single-image transforms | High               |
| `bulk`          | Batch / long-running jobs          | Lower / dedicated  |

`task_acks_late=True` and `worker_prefetch_multiplier=1` are deliberate: a
worker only acks once a task finishes successfully. If a worker dies mid-task,
RabbitMQ redelivers, so progress survives crashes.

The Celery client (FastAPI side) routes by enum — `priority=high_priority`
sends to `high_priority`, `priority=bulk` to `bulk`. Different worker pools
can be scheduled with different concurrency or even on different hosts:

```bash
celery -A app.workers.celery_app worker -Q high_priority --concurrency=8
celery -A app.workers.celery_app worker -Q bulk --concurrency=2
```

## 3. Streaming uploads

`POST /api/v1/uploads` reads the multipart body in `chunk_size_bytes` chunks,
enforcing a hard `max_upload_bytes` limit before each chunk is buffered. The
buffered payload is then handed to the MinIO client via `asyncio.to_thread`
so the blocking SDK call doesn't stall the event loop. For *truly* huge
files, swap this for MinIO's multipart-upload API (`new_multipart_upload` →
`upload_part` → `complete_multipart_upload`) and pass each chunk straight
through.

## 4. Real-time progress

Workers push state changes to Redis on `task-events:<user_id>` channels. The
WebSocket endpoint (`/api/v1/ws/tasks?token=…`) decodes the JWT, subscribes
to that user's channel, and forwards JSON events. This separation means:

- The API and worker fleet are completely decoupled — workers don't need to
  know about active sockets.
- Horizontal scale is trivial — every API replica subscribes independently;
  Redis fan-out handles the rest.
- Each user only sees their own events (channel-per-user).

The same Redis instance handles the rate limiter (`db=0`), Celery results
(`db=1`), and pub/sub. Production deployments would split these into separate
instances or even different products (e.g. KeyDB for pub/sub).

## 5. Observability

Three axes:

1. **HTTP**: `prometheus-fastapi-instrumentator` auto-emits latency
   histograms and status-code counters keyed on the templated route.
2. **Worker**: `app/core/metrics.py` exposes domain counters
   (`mpaas_tasks_completed_total`, `_failed_total`, `_active`) and a duration
   histogram. Celery `task_prerun` / `_postrun` / `_success` / `_failure`
   signals update them.
3. **Infra**: dedicated exporters for RabbitMQ and Redis. RabbitMQ queue
   depth and Redis client count are first-class panels in the dashboard.

The Grafana dashboard is auto-provisioned at boot (`ops/grafana/dashboards/mpaas.json`).

## 6. Security model

- `OAuth2PasswordRequestForm` on `/auth/login` — the `username` field is the
  email. Returns access + refresh tokens.
- JWT (HS256) with `type: access` / `type: refresh` claims. The middleware
  refuses an access token where another type is presented.
- Passwords are hashed with bcrypt via `passlib`.
- `require_admin` dependency guards admin-only routes.
- The WebSocket validates the same access token via a query parameter (the
  browser WebSocket API doesn't support custom headers).
- Result downloads use **presigned MinIO URLs** with a 60-minute expiry —
  artifact bytes never flow back through the API.

## 7. Failure handling

- Celery `autoretry_for=(IOError, OSError)` with `retry_backoff=True` and
  `retry_jitter=True` covers transient MinIO blips.
- On terminal failure (after retries) the task row is marked `FAILED` with
  the exception class + message, and a final `task.update` event is
  published so the UI can render the error.
- `task_acks_late` means a crashed worker doesn't lose the message — it's
  redelivered to a sibling.

## 8. Database schema

```
users
  id (uuid, pk) | email (unique) | hashed_password | full_name | role | is_active | created_at

media_tasks
  id (uuid, pk) | owner_id (fk -> users) | celery_task_id
  kind | priority | status | progress
  source_bucket | source_key | source_filename | source_size_bytes
  result_bucket | result_key
  params (jsonb) | error_message
  created_at | started_at | finished_at
```

Indexes on `owner_id`, `status`, and `celery_task_id` cover the common
queries (list-mine, filter-by-status, find-by-celery-id).
