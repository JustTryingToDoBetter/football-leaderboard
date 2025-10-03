# Real-Time Leaderboard Service

A backend service for real-time leaderboards across multiple games/activities. Users can register, authenticate, submit scores, view ranks, and generate time-boxed reports (daily/weekly). Backed by **Redis Sorted Sets** for O(log N) updates and fast rank queries. Exposes a **FastAPI** HTTP/WS interface with JWT auth.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Data Model (Redis Keys)](#data-model-redis-keys)
- [API Overview](#api-overview)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Development](#development)
- [Testing](#testing)
- [Examples](#examples)
- [Real-Time Updates](#real-time-updates)
- [Security](#security)
- [Performance](#performance)
- [Operational Tasks](#operational-tasks)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **User Authentication**: Register/login with hashed passwords (bcrypt) and JWT access tokens.
- **Score Submission**: Upserts a user’s **best** score per game; full score history retained.
- **Leaderboards**:
  - Per-game top-N and personal rank slices with neighbors.
  - **Global** leaderboard (configurable aggregation, default **sum of best per game**).
  - **Time-boxed** leaderboards (daily/weekly) and top-player reports.
- **Real-Time**: Pub/Sub → WebSocket fan-out for live leaderboard updates.
- **Abuse Controls**: Lightweight Redis-based rate limiting.
- **Observability**: Structured logs on score updates and report queries.
- **Dockerized**: `docker-compose` for API + Redis; one-line bring-up.

---

## Architecture

```
+-----------------+        HTTPS/WS        +----------------+
|  Client (Web/M) |  <------------------>  |   FastAPI API  |
+-----------------+                        |  (uvicorn)     |
         ^                                  +--------+------+
         |   WebSocket live updates                   |
         |   & REST APIs                              | redis-py
         |                                            v
         |                                     +-------------+
         |                                     |   Redis     |
         |  Pub/Sub: chan:updates              |  SortedSets |
         +-------------------------------------+  Hashes     |
                                               |  Lists      |
                                               +-------------+
```

- **FastAPI** serves REST + WebSocket endpoints.
- **Redis** stores leaderboards using **Sorted Sets**, user profiles with **Hashes**, and history via **Lists**.
- On score improvements, the API:
  1) updates the relevant ZSET(s),
  2) appends to history, and
  3) **PUBLISH**es a compact event for live clients.

---

## Data Model (Redis Keys)

**Users**
- `user:{userId}` → Hash: `{ username, email, pw_hash, created_at }`
- `user:by_email` → Hash (email → userId) or Set for existence checking

**Leaderboards (Sorted Sets)**
- Per game best: `lb:game:{gameId}` (`member = user:{id}`, `score = best_score`)
- Global: `lb:global` (sum of per-game bests; materialized or on-the-fly)
- Time buckets (UTC):
  - Daily:  `lb:game:{gameId}:daily:{YYYYMMDD}`
  - Weekly: `lb:game:{gameId}:weekly:{YYYYWW}`

**Score History**
- `hist:user:{userId}:game:{gameId}` → List of JSON strings `{score, at}` (LPUSH newest)

**Aggregation cache (optional)**
- `agg:{userId}` → Hash `{ sum_best }` (for fast global recompute)

**Rate Limiting**
- `rl:score:{userId}:{epochMinute}` → Counter with TTL

**Real-Time**
- Pub/Sub channel: `chan:updates` (JSON events `{scope, userId, oldRank, newRank, score}`)

**Tie-Break Strategy**
- Primary: **higher score wins**.
- On equal scores: earliest `firstAchievedAt` wins → stored in per-user or per-game Hash, resolved app-side.
  *(Alternative: encode ε into the score; simple, but less explicit.)*

---

## API Overview

Base URL: `http://localhost:8000` (dev)

- **Auth**
  - `POST /auth/register` → create user
  - `POST /auth/login` → `{ access_token }`
  - `GET /me` → current user profile

- **Scores**
  - `POST /scores/submit` `{ game_id, score, achieved_at? }`
    Upserts best score (strictly higher). Updates time buckets and history.
  - `GET /scores/history/{game_id}?limit=50`

- **Leaderboards**
  - `GET /leaderboard/game/{game_id}?limit=10`
  - `GET /leaderboard/global?limit=10`
  - `GET /leaderboard/me/{scope}` where `scope ∈ { "global", "game:{id}" }`
    Returns 1-based rank, current score, and ±5 neighbors.

- **Reports**
  - `GET /reports/top?game_id=...&period=daily|weekly&date=YYYYMMDD|YYYYWW&limit=N`
  - `GET /reports/top-weekly-global?week=YYYYWW`

- **Realtime**
  - `GET /ws/leaderboard` (WebSocket) → server subscribes to `chan:updates` and forwards messages.

OpenAPI UI at `/docs` and `/redoc`.

---

## Quick Start

### 1) Prerequisites
- Docker & Docker Compose
- Python 3.11+ (for local dev without Docker)

### 2) Clone & Configure
```bash
git clone https://github.com/<you>/leaderboard.git
cd leaderboard
cp .env.example .env     # edit secrets as needed
```

**`.env.example`**
```
REDIS_URL=redis://redis:6379/0
JWT_SECRET=change-me
JWT_EXPIRES_MIN=60
GLOBAL_AGGREGATION=sum_best   # sum_best | max_best | separate
```

### 3) Docker Compose
```bash
docker compose up --build
# API: http://localhost:8000  | Redis: localhost:6379
```

*(Alternatively: `uvicorn app.main:app --reload` after `pip install -e .` and running Redis locally.)*

---

## Configuration

Environment variables:

| Name                 | Default                    | Description                               |
|----------------------|----------------------------|-------------------------------------------|
| `REDIS_URL`          | `redis://localhost:6379/0` | Redis connection URL                      |
| `JWT_SECRET`         | —                          | HMAC secret for signing JWT               |
| `JWT_EXPIRES_MIN`    | `60`                       | Minutes until access token expiry         |
| `GLOBAL_AGGREGATION` | `sum_best`                 | `sum_best`, `max_best`, or `separate`     |
| `RATE_LIMIT_PER_MIN` | `60`                       | Max score submissions/minute per user     |
| `LOG_LEVEL`          | `INFO`                     | Logging verbosity                         |

---

## Development

Project layout:
```
leaderboard/
  app/
    main.py
    api/
      auth.py
      users.py
      scores.py
      leaderboard.py
      reports.py
      realtime.py
    core/
      config.py
      security.py        # JWT, password hashing
      deps.py            # FastAPI dependencies
    db/
      redis.py           # connection pool
    models/
      dto.py             # Pydantic request/response models
    utils/
      time.py
      zset.py            # helpers for rank windows, unions
  tests/
    unit/
    integration/
  docker-compose.yml
  pyproject.toml / requirements.txt
  Makefile
  README.md
  .env.example
```

**Handy commands**
```bash
make run           # uvicorn dev server
make fmt           # code format (ruff/black)
make test          # run tests
make load-sample   # seed sample users/scores
```

---

## Testing

- **pytest** for unit/integration.
- A Redis **test DB index** (e.g., `/1`) is used to isolate tests.
- Example:
```bash
pytest -q
```

Key tests:
- Auth: register/login, invalid creds, token expiry.
- Scores: higher vs lower score behavior, history append.
- Leaderboards: rank correctness, neighbor windows, empty board behavior.
- Reports: daily/weekly keys and date parsing.

---

## Examples

> Use `Authorization: Bearer <token>` for protected endpoints.

### Register & Login
```bash
http POST :8000/auth/register email=jay@example.com username=jay password=secret
http POST :8000/auth/login email=jay@example.com password=secret
# → { "access_token": "..." }
```

### Submit a Score
```bash
http POST :8000/scores/submit "Authorization:Bearer $TOKEN"   game_id:= "tetris" score:=1234 achieved_at:= $(date +%s)
```

### Top-N Leaderboard
```bash
http GET :8000/leaderboard/game/tetris limit==10 "Authorization:Bearer $TOKEN"
```

### My Rank (with neighbors)
```bash
http GET :8000/leaderboard/me/game:tetris "Authorization:Bearer $TOKEN"
http GET :8000/leaderboard/me/global "Authorization:Bearer $TOKEN"
```

### Report (Daily)
```bash
http GET :8000/reports/top game_id==tetris period==daily date==20251003 limit==20   "Authorization:Bearer $TOKEN"
```

---

## Real-Time Updates

- On accepted score improvements, the API **PUBLISH**es JSON to `chan:updates`.
- The WebSocket endpoint `/ws/leaderboard` fans out messages to connected clients.

**Client sketch**
```js
const ws = new WebSocket("ws://localhost:8000/ws/leaderboard");
ws.onmessage = (e) => {
  const ev = JSON.parse(e.data); // {scope, userId, oldRank, newRank, score}
  // Update UI accordingly
};
```

---

## Security

- **Passwords** hashed with bcrypt (`passlib`).
- **JWT** access tokens with short TTL (`JWT_EXPIRES_MIN`).
- All state-changing routes require auth.
- **Rate limiting** per user per minute (`rl:score:*`).
- Optional **refresh tokens** (revocable, stored per user Set).
- CORS is configurable for front-end origins.

**Cheat/abuse considerations**
- Server-side validation for improbable deltas (e.g., impossible jumps).
- Optionally accept scores only from trusted game servers with a shared secret/signature.
- Admin banlist (Set) with early check in submission path.

---

## Performance

- ZSET operations are O(log N); top-N and rank queries are fast.
- For multi-step updates, consider **Lua** or `WATCH/MULTI/EXEC` for atomicity under contention.
- Global board:
  - **Materialized** (update on every affected per-game change) → faster reads.
  - **On-demand union** (`ZUNIONSTORE`) → cheaper writes, slower reads; cache with TTL.

**Benchmarks**
- Use `hey` or `k6` against `/scores/submit` and leaderboard GETs.
- Track p50/p95/p99 latencies and error rates.

---

## Operational Tasks

**Trim boards** (keep top 1000):
```bash
ZREMRANGEBYRANK lb:game:{gameId} 1000 -1
```

**Rebuild global aggregation (sum of bests)**:
- Batch compute `agg:{userId}.sum` and `ZADD lb:global` accordingly, or
- `ZUNIONSTORE` across all per-game keys into a temp key and swap.

**Rotate time buckets**:
- No rotation needed; keys are time-scoped.
- Optionally expire old time-boxed keys with `EXPIRE` policy.

**Backups**
- Enable Redis RDB/AOF as per ops requirements.

---

## Roadmap

- [ ] Refresh tokens & token revocation lists
- [ ] Redis Streams for durable event log (replay)
- [ ] Cursor-based pagination for deep boards
- [ ] Percentiles endpoint per leaderboard
- [ ] Admin endpoints (user purge, score corrections)
- [ ] Redis Cluster hash-tagging for sharding (`lb:{gameId}`)
- [ ] Metrics & tracing (Prometheus/OpenTelemetry)

---

## Contributing

1. Fork & create a feature branch.
2. Add tests for new behavior.
3. Ensure `make fmt` and `make test` pass.
4. Open a PR with a clear description and rationale.

Commit style: Conventional Commits (`feat:`, `fix:`, `docs:`, …).

---

## License

MIT — see `LICENSE`.
