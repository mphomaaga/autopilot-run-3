# Architecture

One FastAPI backend with a SQLite file, and one React frontend. The browser talks to one address: the frontend server passes `/api` on to the backend, in development (Vite) and in Docker (nginx). So the login cookie just works and CORS isn't needed.

- What to build: `docs/spec.md`
- API contract: `docs/api.yaml`
- Tables and seed data: `docs/data-model.md`

## Folders and owners

| Path | Owner | Notes |
|---|---|---|
| `backend/pyproject.toml`, `backend/Dockerfile`, `backend/.dockerignore` | infra | |
| `backend/app/__init__.py`, `backend/app/api/__init__.py`, `backend/app/config.py` | infra | Scaffold. Nobody else edits them |
| `backend/app/main.py` | infra creates it | Changed once more, by the backend accounts issue |
| `backend/app/db.py`, `backend/app/models/`, `backend/alembic.ini`, `backend/alembic/`, `backend/app/seed.py`, `backend/tests/test_db_*.py` | db | |
| `backend/app/api/`, `backend/app/services/`, `backend/app/clock.py`, `backend/app/errors.py`, `backend/tests/` | backend | Except the files listed above |
| `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/tsconfig*.json`, `frontend/index.html`, `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf` | infra | |
| `frontend/src/` | frontend | infra creates a minimal `main.tsx` and `App.tsx` |
| `docker-compose.yml`, `.github/workflows/`, `.gitignore` | infra | |
| `e2e/` | qa | Later |

Each build issue lists the exact files it may touch.

## Environment variables

| Name | Used by | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | backend | `sqlite:///./caffeine.db` | In Docker: `sqlite:////data/caffeine.db`, on a named volume |
| `COOKIE_SECURE` | backend | `false` | Set to `true` when the app is served over HTTPS |
| `API_PROXY` | Vite dev server | `http://127.0.0.1:8000` | Where the dev server sends `/api` |
| `VITE_USE_MOCK` | frontend, at build or dev start | see "Mock API" | `true` uses the mock API, `false` the real one |

There are no secrets.

## Run it

The quickest way, from the repo root:

```
./dev.sh                    # add "--host" to open it from a phone on the same Wi-Fi
```

It does the backend and frontend steps below, installing only what's missing or changed, then runs both servers until Ctrl+C. Open http://localhost:5173.

Or step by step. Backend, on port 8000 (Python 3.12 or newer):

```
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --port 8000
```

Frontend, on port 5173:

```
cd frontend
npm ci
npm run dev                 # add "-- --host" to open it from a phone on the same Wi-Fi
```

Everything in Docker, on http://localhost:8080:

```
docker compose up --build
```

The backend container runs the migration and the seed, then starts one uvicorn process. One only, because the clean-up task runs inside it.

## Test it

| What | Command |
|---|---|
| Backend | in `backend/`: `.venv/bin/pytest` |
| Frontend | in `frontend/`: `npm ci`, `npm test` (Vitest, helpers in `src/lib/` only), `npm run build` (type check and bundle) |

CI runs both on every PR, then builds the Docker images, starts them and calls `/api/health` through nginx.

Smoke test against a running, seeded backend. There are no sample accounts, so it signs up:

```
curl -i localhost:8000/api/health
curl -i -c jar.txt -H 'Content-Type: application/json' -d '{"username":"smoke_test","password":"smoke-test-1"}' localhost:8000/api/auth/signup
curl -i -b jar.txt localhost:8000/api/drinks
curl -i -b jar.txt localhost:8000/api/estimate
```

Expected: 200, 201 (409 if you've run it before: use `/api/auth/login`, which returns 200), 200 with 20 drinks, 200.

## Error format

Every error the API returns, including 404 for an unknown path, 405 and 500, looks like this:

```json
{"error": {"code": "entry_locked", "message": "You can only change drinks from today and yesterday."}}
```

`code` is one of the codes in `docs/api.yaml`. `message` is one plain sentence the frontend can show. For `validation_error` it names the field and the problem, and never repeats the value sent (it could be a password).

Backend code raises `ApiError(status, code, message)` from `app/errors.py`. The handlers registered in `main.py` turn it, and FastAPI's own errors, into this format.

## Backend

Plain `def` endpoints and synchronous SQLAlchemy. Endpoints in `app/api/` stay thin: they check input and call `app/services/`.

**Routers are found automatically.** `app/api/__init__.py` has `include_routers(app)`. It imports every module in `app/api/` and adds its `router`, if it has one, under `/api`. So a new file needs no change to `main.py`, and two issues never edit the same file. A router's own paths leave out `/api`.

| Module | Holds |
|---|---|
| `app/db.py` | `engine`, `SessionLocal`, `get_db()` |
| `app/models/__init__.py` | `Base`, `User`, `Session` (the login session), `Drink`, `LogEntry`, `Friendship`, `UTCDateTime` |
| `app/clock.py` | `get_now()`: the current UTC time, whole seconds. Every endpoint that needs the time uses `Depends(get_now)`, and passes it on to services as an argument. Nothing else reads the clock, except the clean-up task, which calls `get_now()` |
| `app/services/days.py` | `TZ` (Africa/Johannesburg), `local_date(dt)`, `day_bounds(date)`: start and end of a local day as UTC times, start included, end not |
| `app/services/retention.py` | `retention_cutoff(now)` (now minus 90 days), `purge(db, now)` |
| `app/api/deps.py` | `get_current_user` |

**Login.** The cookie holds a random token (`secrets.token_urlsafe(32)`). The database holds only its SHA-256 hash. Passwords are hashed with argon2id (`argon2-cffi`, default settings), which handles all 128 characters; bcrypt stops at 72 bytes.

**Clean-up.** `purge` deletes log entries older than the cutoff and expired sessions. A background task in the app's lifespan runs it at startup and then every hour. An error is logged and never stops the app. Because an entry can outlive the cutoff by up to an hour, favourites and the most-logged drink also filter on `consumed_at >= retention_cutoff(now)`.

**Test fixtures** in `tests/conftest.py`, made by the accounts issue and used by every later backend issue:

| Fixture | What it does |
|---|---|
| `db` | A SQLAlchemy session on an empty test database with all tables |
| `make_client()` | Returns a new signed-out `TestClient` on that database, with its own cookies |
| `sign_up(username)` | Returns a `TestClient` signed in as a new user with that name |
| `set_now(dt)` | Fixes the time `get_now` returns. Tests start at 2026-03-10 12:00 Africa/Johannesburg |

## Caffeine maths

`app/services/caffeine.py` is pure functions: no database, no clock.

- **Amount at time t** = the sum, over the user's drinks had at or before t, of `caffeine_mg * 0.5 ** (hours since the drink / 5)`. Drinks had after t count for nothing.
- **Safe to sleep:** with `c` = the amount now, it's safe now if `c < 50`. Otherwise the time is now plus `5 * log2(c / 50)` hours, rounded to the nearest second, then up to a whole minute. The rounding to a second matters: without it, floating-point noise turns 23:00 into 23:01.
- **Today's total** = the sum of `caffeine_mg` for drinks had today. It doesn't decay.
- **Limit reached** when today's total is at least 400. Compare with `total >= 400 - 1e-6`. Storing mg per 100 ml adds tiny floating-point errors: five servings of a custom drink with 80 mg in 333 ml add up to 399.99999999999994, not 400.
- **Bedtime date:** 12:00 to 23:59 is today, even when it has passed. 00:00 to 11:59 is today if it's later than now, otherwise tomorrow.
- **Curve:** from 00:00 today to 24:00 today, or to the bedtime if that's later. The points are described in `docs/api.yaml`.

Worked examples. Each one is a unit test. Times are Africa/Johannesburg.

| Case | Drinks | Expected |
|---|---|---|
| One drink | 160 mg at 08:00 | 160 at 08:00, 80 at 13:00, 40 at 18:00. Seen from 08:00, safe to sleep at 16:24 |
| Two overlapping | 80 mg at 08:00 and 80 mg at 13:00 | 80 at 08:00, 120 at 13:00, 60 at 18:00. Seen from 18:00, safe to sleep at 19:19 |
| Logged in the past | 100 mg had at 08:00, logged at 13:00 | 50 at 13:00, not 100. Exactly 50 isn't below 50, so not safe yet: the time is 13:00 |
| Just before midnight | 100 mg at 23:50 yesterday, now 00:10 | 95.484 now. The curve starts at 97.716. Today's total is 0 and yesterday's is 100. Safe to sleep at 04:50 |

Bedtime examples:

| Bedtime | Now | Marker | Curve ends |
|---|---|---|---|
| 23:00 | 23:30 | 23:00 today | 24:00 today |
| 00:30 | 00:10 | 00:30 today | 24:00 today |
| 00:30 | 00:30 | 00:30 tomorrow | 00:30 tomorrow |
| 00:00 | any time | 00:00 tomorrow | 24:00 today (the same moment) |
| 11:59 | 12:00 | 11:59 tomorrow | 11:59 tomorrow |

## Frontend

React, TypeScript and React Router. No chart, state or UI library: the curve and the week chart are plain SVG or CSS. Phone first: everything works at 360 px wide without sideways scrolling, and tap targets are at least 44 px high.

| Route | File in `src/screens/` | Screen |
|---|---|---|
| `/signin` | `account/SignIn.tsx` | Sign in / sign up |
| `/settings` | `account/Settings.tsx` | Settings: bedtime, sign out |
| `/` | `home/Home.tsx` | Home / now |
| `/week` | `home/Week.tsx` | 7-day summary |
| `/log` | `log/LogDrink.tsx` | Log a drink. `/log?drink=<id>` opens with that drink picked |
| `/drinks/new` | `log/AddDrink.tsx` | Add custom drink |
| `/history` | `log/History.tsx` | Today's and yesterday's log |
| `/favourites` | `social/Favourites.tsx` | Favourites |
| `/friends` | `social/Friends.tsx` | Friends |

The frontend shell issue creates the router and a placeholder for every screen, each a default export. Later issues replace only the screens in their own folder, and keep their styles there as CSS modules. The bottom bar has Home, Log, My log, Favourites and Friends. Settings is in the header, and the week is linked from Home.

Shared code, all made by the shell issue:

| File | Holds |
|---|---|
| `src/api/types.ts` | A type for every schema in `docs/api.yaml` |
| `src/api/client.ts` | Sends requests and throws `ApiError` (`status`, `code`, `message`). The only place that knows about mock or real |
| `src/api/endpoints.ts` | One typed function per endpoint, named after its `operationId`. Screens call only these |
| `src/lib/time.ts` | Africa/Johannesburg helpers: show a time, show a time with its day when it isn't today, turn a date and `HH:MM` into a date-time with `+02:00`. They never use the phone's own time zone. South Africa has no daylight saving |
| `src/lib/format.ts` | `formatMg` (whole mg), `formatStars` (1 decimal) |
| `src/components/` | Layout, `Disclaimer`, error message |

`Disclaimer` shows exactly "rough estimate, not medical advice". Every screen that shows an amount of caffeine shows it: Home, 7-day summary, Log a drink, Add custom drink, and today's / yesterday's log.

### Mock API

Screens are built before the backend exists, so `client.ts` can send requests to handlers in `src/mocks/` instead of the network. There's one file per area: `account.ts`, `log.ts`, `home.ts`, `social.ts`. The shell issue fills in `account.ts` and makes the others with an empty list. Each screens issue fills in its own.

Mocks follow `docs/api.yaml`, including the errors the screens must handle. They keep their data in memory. Areas don't share data, so a drink logged in the mock doesn't have to change the mock home screen.

Until the last frontend issue, the mock is on unless `VITE_USE_MOCK=false`. That issue turns it around: the real API is used unless `VITE_USE_MOCK=true`, and the production bundle leaves the mocks out.
