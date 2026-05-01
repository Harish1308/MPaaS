# API reference

Live OpenAPI: <http://localhost:8000/docs>

All authenticated endpoints expect `Authorization: Bearer <access_token>`.

## Auth

| Method | Path                    | Notes                                                         |
| ------ | ----------------------- | ------------------------------------------------------------- |
| POST   | `/api/v1/auth/register` | `{ email, password, full_name? }`                             |
| POST   | `/api/v1/auth/login`    | OAuth2 password form: `username=<email>&password=…`           |
| POST   | `/api/v1/auth/refresh`  | `{ refresh_token }` → new access + refresh                    |
| GET    | `/api/v1/auth/me`       | Current user                                                  |

## Uploads

| Method | Path               | Notes                                              |
| ------ | ------------------ | -------------------------------------------------- |
| POST   | `/api/v1/uploads`  | multipart `file=…` — returns `object_key` to chain |

## Tasks

| Method | Path                                | Notes                                                 |
| ------ | ----------------------------------- | ----------------------------------------------------- |
| POST   | `/api/v1/tasks`                     | Create + enqueue                                      |
| GET    | `/api/v1/tasks?status=&limit=&offset=` | List own tasks                                     |
| GET    | `/api/v1/tasks/{id}`                | Get one                                               |
| GET    | `/api/v1/tasks/{id}/download`       | Presigned MinIO URL (60-minute expiry)                |
| POST   | `/api/v1/tasks/{id}/cancel`         | Revoke + mark `cancelled`                             |

### Task `kind` parameters

```jsonc
// resize
{ "width": 800, "height": 600, "format": "webp", "quality": 85 }

// thumbnail
{ "size": 256, "format": "jpeg", "quality": 80 }

// convert
{ "format": "png" }
```

## WebSocket

```
ws://localhost:8000/api/v1/ws/tasks?token=<access_token>
```

Server pushes:

```json
{
  "type": "task.update",
  "task_id": "…",
  "status": "running",
  "progress": 70,
  "result_key": null,
  "error": null,
  "ts": "2026-04-28T11:23:00.000Z"
}
```

Send `ping` to keep alive — server replies `pong`.

## Admin

| Method | Path              | Notes              |
| ------ | ----------------- | ------------------ |
| GET    | `/api/v1/users`   | Admin role only    |

## System

| Method | Path        |
| ------ | ----------- |
| GET    | `/health`   |
| GET    | `/metrics`  |
| GET    | `/`         |
