# StatiFy

StatiFy is a statistical data analysis and reporting tool. This repository currently contains Phase 1 only: the React/FastAPI foundation, database schema, Supabase Auth token verification, and a basic service-status round trip.

## Architecture

```text
React + TypeScript + Tailwind
            ↓
          FastAPI
            ↓
        SQLAlchemy
            ↓
    Supabase PostgreSQL
```

React communicates with the application through FastAPI only. The frontend does not connect directly to Supabase PostgreSQL or the Supabase data API.

## Supabase configuration

1. Create a Supabase project.
2. Copy the PostgreSQL connection string from Supabase Database settings.
3. Copy `.env.example` to `backend/.env` and replace the placeholders.
4. Ensure the Supabase project uses the expected JWT issuer and audience (`authenticated`).
5. Supabase's JWKS endpoint is used by FastAPI to validate access-token signatures. The verifier caches the key set for five minutes.

No secrets belong in source control. The repository ignores `.env` files, virtual environments, `node_modules`, caches, and build output.

## Backend setup

From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

The backend exposes:

- `GET /api/health`
- `GET /api/health/db`
- `GET /api/auth/me` (requires `Authorization: Bearer <Supabase access token>`)

The initial migration creates relational `User`, `Dataset`, `DatasetColumn`, `DatasetRow`, `AnalysisResult`, and `Report` tables. Raw dataset rows use JSONB values keyed by dataset column names.

## Frontend setup

From `frontend/`:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

The frontend calls the FastAPI base URL from `VITE_API_BASE_URL`. For local verification of `/api/auth/me`, set a temporary access token in the browser console:

```js
sessionStorage.setItem("statify_access_token", "<Supabase access token>")
```

The token is sent only to FastAPI.

## Tests and checks

Backend tests:

```powershell
cd backend
python -m pytest
```

Frontend checks:

```powershell
cd frontend
npm test
npm run build
```

The backend test suite covers health routes, database session behavior with an isolated test database, JWT validation failures, protected-route rejection, user mapping, and model metadata. Supabase connectivity and a real migration require valid `backend/.env` credentials.

## Deferred phases

Statistical calculations, variable classification, analysis selection, validation rules, t-tests, ANOVA, regression, charts, and PDF reporting are intentionally not implemented in Phase 1. Statistical assumptions and thresholds will be specified in their respective later phases.

