# TransitPulse

TransitPulse turns raw trip records into a dashboard for exploring passenger demand, fare revenue and on-time performance. Import a CSV or JSON file, inspect rejected rows and compare routes by date. Reimporting the same trip IDs updates existing records.

The included dataset covers 540 fictional trips across six routes. The app uses a shared workspace for local demonstrations.

| Component | Local setup | Docker Compose |
| --- | --- | --- |
| Dashboard | React and Vite | React and Nginx |
| API | Django REST Framework | Django REST Framework |
| Data processing | Pandas, synchronous | Pandas, Celery and Redis |
| Database | SQLite | PostgreSQL |

## Quick start (Windows, no Docker)

Install **Python 3.12** and **Node.js 22+** (with npm) and enable them on PATH. Extract this ZIP and double-click `start_windows.bat` in the project root. The first run needs internet to install packages; it will open two terminal windows. Keep them open.

Open **http://localhost:5173** when the servers have started.

- Username: **demo**
- Password: **TransitPulse@2026**
- Backend: http://localhost:8000
- Swagger docs: http://localhost:8000/api/docs/
- Django admin: http://localhost:8000/admin/ (requires a separate superuser)
- Dataset: 540 fictional trips, 6 route names, December 1–30, 2026

This route uses SQLite and synchronous ETL so Redis and PostgreSQL do not need to be installed. Demo credentials are for local testing only.

## Option 2: Docker Desktop with PostgreSQL, Celery and Redis

Install and start Docker Desktop. From the extracted project root:

```bash
docker compose up --build
```

Wait until the backend and frontend report ready. Visit http://localhost:5173 and sign in with the demo credentials above. The Compose stack runs 6 services: PostgreSQL, Redis, Django backend, Celery worker, Celery Beat scheduler, and React/Nginx. Uploaded files are queued in Redis and processed by the worker. Beat runs a demonstration refresh of the bundled dataset every 24 hours while running. PostgreSQL persists data in a named volume.

```bash
docker compose logs -f backend worker beat
docker compose down
# Delete all database data ONLY if you intend to reset the local demo:
docker compose down -v
```

The default Compose configuration is development-only, bound to localhost. Optional settings are documented in `.env.example`; if you change the demo password before first seeding, type that password on login rather than the default. Subsequent seeding preserves the existing account password. The seed upserts the synthetic trips each backend startup; other trip IDs are retained.

## Option 3: Manual local setup

Open two terminals in the root.

Terminal 1 (Windows):
```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver
```

Linux/macOS: substitute `.venv/bin/python` for `.venv\Scripts\python`; use `python3 -m venv .venv` if necessary.

Terminal 2:
```bash
cd frontend
npm ci
npm run dev
```

Visit http://localhost:5173. To create a separate administrator, run `python manage.py createsuperuser` using the activated backend virtual environment. The demo user is not an admin.

## What to try

1. Sign in. The overview shows total trip count, passenger boardings, total fare revenue, on-time percentage, daily passenger trends and route performance.
2. Filter by route and dates, or inspect individual trips with pagination.
3. Open **Data pipelines**, select `data/dirty_example.csv`. It contains four rows: one valid unique trip, one duplicate and two invalid records. Read the run details.
4. Upload `data/example_import.json` (two valid new trip IDs).
5. Upload the same file again; the database upserts rows instead of inflating counts.
6. Click **Load bundled sample** to reprocess sample data.
7. Open Swagger docs; use the login endpoint, copy the access JWT and authorize API requests as Bearer token.

## Architecture

```mermaid
flowchart LR
  A[CSV / JSON / trusted HTTPS source] --> B[Django REST API or management command]
  B --> C[PipelineRun record]
  C --> D[Celery worker via Redis or synchronous local mode]
  D --> E[Pandas extraction and validation]
  E --> F[Transactional upsert via Django ORM]
  F --> G[(PostgreSQL or SQLite)]
  G --> H[DRF analytics and filtered trip endpoints]
  H --> I[React dashboard]
  J[Celery Beat] --> D
```

### Data model

- **Trip:** unique trip ID, service date, route, vehicle, passengers, delay minutes, distance in km, total fare in INR, update time.
- **PipelineRun:** source, format, queued/running/completed/failed status, row counters, up to 20 validation error examples, timestamps and submitting user. Uploaded raw content is cleared after processing or failure.
- **User:** Django account, JWT access/refresh tokens. Authenticated members share the demo data.

### ETL behavior

- Extract with Pandas CSV parsing (UTF-8) or a JSON array of objects.
- Transform: trim whitespace, normalize route/vehicle/ID to upper case, validate dates, numeric ranges and required values. First valid row per duplicate ID wins within a batch. Reject invalid rows individually; reject the entire file if parsing or required columns fail.
- Load: one transaction, batch upsert on unique trip ID. Existing trips are updated; new trip IDs inserted. Loaded count means accepted rows, not necessarily new inserts.
- Monitor: run state and validation examples. Completed does not imply zero rejected rows.
- Queue: local mode executes in the HTTP request; Docker sends task to a separate Celery worker through Redis. Beat demonstrates periodic scheduling using the bundled file.
- On-time: delay ≤ 5 minutes. Fare column is total collected fare per trip (not per-passenger fare).

Expected file columns:

```csv
trip_id,service_date,route,vehicle,passengers,delay_minutes,distance_km,fare_inr
TP-NEW-001,2026-12-30,Harbour Loop,BUS-001,45,3,19.50,1890.00
```

Maximum upload: 2 MiB and 20,000 data rows; date format YYYY-MM-DD. CSV and JSON use the same field names. No personal data is required.

You can import a local file without the frontend:
```bash
cd backend
python manage.py import_trips ../data/example_import.json
```
or explicitly fetch a trusted HTTPS JSON API returning the same schema:
```bash
python manage.py import_api https://your-trusted-api.example/trips
```
The URL above is a placeholder; the project includes no live provider or API credentials. This feature is an operator CLI, not a browser-accessible arbitrary-URL endpoint. Do not fetch untrusted URLs.

## API

Base URL: `http://localhost:8000/api/`.

| Method | Path | Purpose |
|---|---|---|
| GET | /health/ | Service status |
| POST | /auth/login/ | JWT username/password login |
| POST | /auth/refresh/ | Refresh access token |
| GET | /trips/ | Filterable paginated trip list |
| GET | /routes/ | Available routes |
| GET | /analytics/ | Aggregate KPIs, trends and route metrics |
| POST | /pipeline/upload/ | Multipart file import (field: file) |
| POST | /pipeline/sample/ | Import bundled data |
| GET | /pipeline/runs/ | Paginated job history |
| GET | /pipeline/runs/{id}/ | Run details, status and counters |
| GET | /schema/ | OpenAPI schema |
| GET | /docs/ | Swagger UI |

Trip and analytics filters: `route`, `start`, `end`, `search`. The UI uses route/date filters on overview and additionally search on trip records.

### Example API testing (PowerShell)
```powershell
$token = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/login/ -ContentType application/json -Body '{"username":"demo","password":"TransitPulse@2026"}'
$headers = @{ Authorization = "Bearer $($token.access)" }
Invoke-RestMethod -Uri http://localhost:8000/api/analytics/ -Headers $headers
Invoke-RestMethod -Uri http://localhost:8000/api/trips/?route=HARBOUR%20LOOP -Headers $headers
```

## Tests and verification

```bash
cd backend
python manage.py check
python manage.py test pipeline
python manage.py spectacular --file openapi.yaml --validate
cd ../frontend
npm run build
```

The Django tests exercise authentication, CSV and JSON ingestion, duplicate handling, validation, filtering, task processing and payload privacy. They use SQLite and synchronous task execution.

## Before production deployment

This is a portfolio demo, not a production-ready transit system. For an actual deployment: disable DEBUG and demo seeding, set strong secrets, implement HTTPS and appropriate host/CORS/CSRF settings, configure a production WSGI server and static assets, secure PostgreSQL/Redis credentials and network access, add roles and organization-level dataset restrictions, verify external data permissions, implement task retry/recovery for interrupted jobs, add operational monitoring/backups and load tests. Replace all demo credentials before exposing the application to a network. AWS deployment is an optional future exercise.
