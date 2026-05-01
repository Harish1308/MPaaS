# MPaaS — Media Processing as a Service

A real-time, distributed task orchestrator for media processing. Users upload images, the API streams them to object storage, Celery workers transform them across a multi-priority queue topology, and the React UI streams progress back over a WebSocket — with full Prometheus + Grafana observability.

Built to demonstrate production-grade async Python, queue topology design, and end-to-end observability — not just CRUD.

---

## Highlights

- **Async FastAPI** with SQLAlchemy 2.0 `Mapped` style and `AsyncSession`
- **Celery + RabbitMQ** with two routed queues (`high_priority`, `bulk`), late acknowledgement, retry/backoff with jitter
- **Streaming uploads** straight to **MinIO** (S3-compatible) — no full-file buffering
- **Live updates** via Redis pub/sub fan-out and WebSocket push
- **OAuth2 password flow + JWT** access/refresh tokens, role-based admin endpoints
- **Custom Prometheus metrics** for task throughput, duration histograms, queue saturation, plus auto-instrumented HTTP latency
- **Grafana dashboard provisioned at boot** with task / queue / HTTP panels
- **Alembic migrations** with stable naming convention
- **Redis-backed sliding-window rate limiter** on hot endpoints
- **Docker Compose** brings up the entire stack (`make up-build`)

---

## Architecture

```
┌──────────────┐       upload        ┌──────────────┐
│  React SPA   │ ───────────────────▶│   FastAPI    │
│  (Vite)      │ ◀── WebSocket ─────│   /api/v1    │
└──────────────┘     task events     └──────┬───────┘
                                            │ SQLAlchemy 2.0 (async)
                                            ▼
                                     ┌──────────────┐
                                     │  PostgreSQL  │
                                     └──────────────┘
                                            ▲
                                            │ sync engine
       enqueue                              │
       ┌─────────────────────┐  consume   ┌──────────────┐
       │      RabbitMQ       │◀──────────▶│  Celery      │
       │  high_priority,     │            │  Worker(s)   │
       │  bulk               │            │  + Pillow    │
       └─────────────────────┘            └──────┬───────┘
                                                 │
                                                 ▼
                                         ┌──────────────┐
                                         │    MinIO     │
                                         │ (S3 bucket)  │
                                         └──────────────┘
                                                 │ pub/sub
                                                 ▼
                                         ┌──────────────┐
                                         │    Redis     │ ──▶ FastAPI WS
                                         └──────────────┘

           Prometheus  ◀── /metrics ──  api · flower · rabbitmq-exporter · redis-exporter
                │
                ▼
              Grafana
```

The full lifecycle:

1. Client `POST /api/v1/uploads` (multipart) → API streams chunks into the MinIO `uploads` bucket and returns an object key.
2. Client `POST /api/v1/tasks` with the object key + parameters → API persists a `MediaTask` row, dispatches a Celery task to the appropriate queue, and stores the Celery ID.
3. Worker consumes the task, fetches the source from MinIO, applies the Pillow transform, writes the result to the `artifacts` bucket, and updates the `MediaTask` row.
4. Worker publishes a `task.update` event to Redis on `task-events:<user_id>`.
5. The user's WebSocket subscriber forwards each event to the connected React client.
6. Client may then `GET /api/v1/tasks/{id}/download` to receive a presigned MinIO URL.

See [`docs/architecture.md`](docs/architecture.md) for a deeper dive.

---

## Screenshots

### Dashboard — live task progress via WebSocket
![Dashboard](docs/screenshots/dashboard.png)

### Upload panel — drag-and-drop with queue selection
![Upload](docs/screenshots/upload.png)

### FastAPI Swagger UI — interactive API docs
![Swagger](docs/screenshots/swagger.png)

### Grafana — task throughput & queue depth
![Grafana](docs/screenshots/grafana.png)

### Flower — real-time Celery worker monitoring
![Flower](docs/screenshots/flower.png)

### RabbitMQ Management — queue topology view
![RabbitMQ](docs/screenshots/rabbitmq.png)

---

## Tech stack

| Layer            | Choice                                                              |
| ---------------- | ------------------------------------------------------------------- |
| API              | FastAPI 0.115, Pydantic 2, OAuth2 password flow + JWT (HS256)       |
| ORM / Migrations | SQLAlchemy 2.0 (async + sync engines), Alembic                      |
| Database         | PostgreSQL 16                                                       |
| Cache / Pub-Sub  | Redis 7 (Celery result backend, rate limit, task event fan-out)     |
| Broker / Workers | RabbitMQ 3.13 + Celery 5.4 (multi-queue routing)                    |
| Object storage   | MinIO (S3 API)                                                      |
| Image processing | Pillow                                                              |
| Frontend         | React 18 + Vite, Vanilla CSS                                        |
| Observability    | Prometheus, Grafana, prometheus-fastapi-instrumentator, Flower      |
| Container        | Docker Compose                                                      |

---

## Quick start

> Requires Docker Desktop + Docker Compose v2.

**Git Bash / WSL / macOS / Linux:**
```bash
git clone https://github.com/<you>/mpaas.git
cd mpaas
make up-build           # copies .env.example → .env, builds images, starts everything
```

**Windows (PowerShell / CMD — no `make` installed):**
```powershell
git clone https://github.com/<you>/mpaas.git
cd mpaas
copy .env.example .env          # one-time setup
docker compose up -d --build
```

The first boot pulls images and runs `alembic upgrade head` automatically. Once it's up:

| Surface          | URL                                            |
| ---------------- | ---------------------------------------------- |
| React UI         | http://localhost:5173                          |
| FastAPI Swagger  | http://localhost:8000/docs                     |
| FastAPI Redoc    | http://localhost:8000/redoc                    |
| MinIO Console    | http://localhost:9001 (`minioadmin` / `minioadmin123`) |
| RabbitMQ UI      | http://localhost:15672 (`mpaas` / `mpaas_pw`)  |
| Flower           | http://localhost:5555                          |
| Prometheus       | http://localhost:9090                          |
| Grafana          | http://localhost:3000 (`admin` / `admin`)      |

Tear down with `make down`. Wipe volumes with `make nuke`.

### Try it from the UI

1. Visit http://localhost:5173, click **Create an account**, register, sign in.
2. Drop an image into the upload card, choose **Resize / Thumbnail / Convert**, set the priority queue, click **Process**.
3. Watch the task move through `pending → queued → running → success` live (WebSocket).
4. Click **Download result** to fetch the processed artifact via a presigned URL.

### Try it from the API

```bash
# Register
curl -sX POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@local","password":"demo12345"}'

# Login (OAuth2 password form)
TOKEN=$(curl -sX POST http://localhost:8000/api/v1/auth/login \
  -d 'username=demo@local&password=demo12345' \
  -H 'Content-Type: application/x-www-form-urlencoded' | jq -r .access_token)

# Upload
KEY=$(curl -sX POST http://localhost:8000/api/v1/uploads \
  -H "Authorization: Bearer $TOKEN" \
  -F 'file=@./photo.jpg' | jq -r .object_key)

# Enqueue task
curl -sX POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{
    \"kind\":\"resize\",
    \"priority\":\"high_priority\",
    \"source_key\":\"$KEY\",
    \"source_filename\":\"photo.jpg\",
    \"source_size_bytes\":123456,
    \"params\":{\"width\":800,\"height\":600,\"format\":\"webp\"}
  }"
```

---

## Repo layout

```
mpaas/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # auth, uploads, tasks, users, ws routers
│   │   ├── core/          # config, security, logging, metrics
│   │   ├── crud/          # user / task data access
│   │   ├── db/            # async engine, models, base
│   │   ├── schemas/       # Pydantic request/response models
│   │   ├── services/      # storage (MinIO), pubsub, rate limit
│   │   └── workers/       # Celery app, image_tasks, signals
│   ├── alembic/           # migrations
│   ├── tests/             # smoke tests (pytest)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/              # React + Vite + Vanilla CSS
├── ops/
│   ├── prometheus/prometheus.yml
│   └── grafana/           # provisioned dashboards + datasources
├── docs/architecture.md
├── docker-compose.yml
├── Makefile
├── .env.example
└── README.md
```

---

## Useful Make targets

```text
make up-build      # rebuild images & start the full stack
make up            # start (no rebuild)
make down          # stop containers, keep volumes
make nuke          # stop + drop volumes (destroys data)
make migrate       # apply Alembic migrations inside the api container
make revision m=…  # autogenerate a new revision
make test          # run pytest in the api container
make logs          # tail logs from all services
make backend-shell # shell into the api container
make worker-shell  # shell into the celery worker
```

---

## Production checklist

What's already in: structured logging, JWT refresh tokens, rate limiting, retry with backoff + jitter, late acknowledgement, healthchecks, provisioned dashboards, signed download URLs.

What you'd add for actual production:

- HTTPS via a reverse proxy (Caddy / Traefik / Nginx)
- Token revocation list backed by Redis
- Alembic migrations gated through CI
- Per-tenant quotas in addition to per-user rate limits
- DLQ consumer that surfaces poisoned messages in the admin UI
- Trace propagation (OpenTelemetry) and log correlation IDs
- Worker autoscaling (KEDA on queue depth) when running on Kubernetes

---

## License

[MIT](LICENSE)
