# StatiFy

StatiFy is a statistical data analysis and reporting tool. The React workspace uses the existing FastAPI services for dataset import and classification, statistical recommendations, analyses, saved results, and PDF reports.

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

For a manual backend restart on Windows, use
`.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000`
from `backend/`. This selects the installed project dependencies even when the
virtual environment is not activated. A global `python -m uvicorn` can leave a
reloader holding the port while its API worker fails with missing dependencies.

The backend exposes:

- `GET /api/health`
- `GET /api/health/db`
- `GET /api/auth/me` (requires `Authorization: Bearer <Supabase access token>`)
- `GET /api/dashboard` (owner-scoped totals and analysis usage)
- Dataset import/manual creation, preview, classification, and row/column operations under `/api/datasets`.
- Statistical calculations and saved results under `/api/datasets/{id}/analysis`.
- PDF generation and downloads under `/api/datasets/{id}/reports`.
- Temporary public analysis under `/api/guest`.

The initial migration creates relational `User`, `Dataset`, `DatasetColumn`, `DatasetRow`, `AnalysisResult`, and `Report` tables. Raw dataset rows use JSONB values keyed by dataset column names.

## Frontend setup

After completing backend setup, `npm run dev` starts the local FastAPI backend
and then Vite together. It reuses an already healthy backend at the configured
local API address. Ctrl+C stops the processes it started; a separately started
backend stays running. Use `npm run dev:frontend` to start only Vite. A remote
`VITE_API_BASE_URL` continues to use that remote backend.

From `frontend/`:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` in `frontend/.env.local` to enable the login page. Use the publishable (or legacy anon) key, never a service-role key. The frontend calls FastAPI at `VITE_API_BASE_URL` (default `http://localhost:8000/api`). Supabase handles sign-in and session refresh; the existing FastAPI `/api/auth/me` endpoint verifies the resulting access token before the user enters the workspace. Dataset and analysis requests continue to go through FastAPI.

In Supabase **Authentication → URL Configuration**, add the frontend callback URLs to **Redirect URLs**: `http://localhost:5173/?auth=confirmation`, `http://localhost:5173/?auth=oauth#/login`, and `http://localhost:5173/?auth=recovery#/login` for local development. Add the matching production URLs when deployed. Keep the Site URL pointed at the public StatiFy origin. New signups send the confirmation link to `/?auth=confirmation`; after Supabase verifies it, the login page checks the confirmed user and shows a confirmation screen. Links sent before this change can still use the old Site URL.

The email appearance is controlled in Supabase **Authentication → Email Templates → Confirm signup**, not by the frontend. A branded, copy-ready template is in [`frontend/auth/confirm-signup-email.html`](frontend/auth/confirm-signup-email.html); use `Confirm your StatiFy account` as its subject. Keep `{{ .ConfirmationURL }}` intact so Supabase verifies the address and preserves the requested redirect. New free-tier projects using Supabase's default email provider may have template editing disabled; use the default template or configure custom SMTP before applying the branded template.

If signup returns without a session, the page cannot guarantee that an email was sent: the address may already belong to a confirmed account. Try **Sign in** first, especially after clicking an earlier confirmation link. For an account still awaiting confirmation, use **Resend confirmation link**. If no email arrives, check spam and Supabase **Authentication → Users** and **Logs** for the project's delivery status; the built-in mail provider has a project-wide limit of two emails per hour. Do not repeatedly create accounts to troubleshoot delivery.

## Tests and checks

Backend tests:

```powershell
cd backend
python -m pytest
```

## Statistical validation and numerical accuracy

The Chi-Square endpoint rejects runs whose expected cell frequencies violate its
assumptions, explains the violation, and does not save a result. Its request schema
rejects a `force` field; the analysis service has no bypass argument.

The project plan lists SciPy as a recommended technology, but also says to use
statistical libraries only when needed. StatiFy currently computes the t and F
distribution probabilities with a pure-Python regularized incomplete beta
implementation. This keeps the existing statistical architecture consistent
with the Chi-Square module and avoids a compiled SciPy runtime dependency that
can be blocked by application-control settings on some Windows machines.
SciPy remains an independent validation reference.

Fixed SciPy 1.16.3 reference cases in `backend/tests/test_distributions.py` run
without SciPy installed. For a broader optional comparison, run
`python scripts/audit_distributions.py` from `backend/` in an environment with
SciPy. The audit covers 1,421 t/F probability and t critical-value comparisons,
including fractional, low, and high degrees of freedom; near-zero and extreme
statistics; and p-values near 0.05. In that grid, the largest absolute
probability difference was `5.62e-13` (F CDF), and the largest absolute t
critical-value difference was `1.75e-9` at a critical value near 100
(`1.75e-11` relative). These are measured ranges, not a claim about every
possible floating-point input.

Frontend checks:

```powershell
cd frontend
npm test
npm run build
```

The backend test suite covers health routes, database session behavior with an isolated test database, JWT validation failures, protected-route rejection, user mapping, and model metadata. Supabase connectivity and a real migration require valid `backend/.env` credentials.

### Reproducible installs and CI

For the tested Python 3.11 dependency set, install `backend/requirements-lock.txt`
before installing the project with `python -m pip install --no-deps -e .`.
Use `npm ci` in `frontend/` so its lockfile determines the installed versions.
The GitHub Actions workflow runs both suites and the frontend build, and starts
an isolated PostgreSQL 17 service for real migration, JSONB, and concurrency tests.
That workflow must be committed and run on GitHub before claiming CI validation.

Local PostgreSQL integration tests require an explicitly disposable database:
set `STATIFY_TEST_POSTGRES_URL` to a connection on localhost with database name
`statify_test`. These tests refuse hosted databases and other names. Without this
variable, the three PostgreSQL integration tests are skipped and reported as such.

### Dataset versions and statistical conditions

Every new saved analysis records a SHA-256 fingerprint of the source columns,
classifications, and rows. Results from changed data, and legacy results without
a fingerprint, are labeled stale or unverified. New PDFs exclude them by default;
explicitly selecting stale results returns an error. A report considers at most the
latest 100 saved results and discloses omitted older results; explicit selections
are also limited to 100. Run the analysis again to
include it. PDFs display their data fingerprint and identify excluded results.
Previously generated PDFs remain immutable snapshots.

Execution validates the named measurement/grouping roles separately from the
order-independent recommendation engine. Cells support text, finite numbers,
booleans, and null. Nested objects, lists, NaN, and infinity are rejected.
Zero within-group variance and failed equal-variance checks block standard ANOVA;
Welch ANOVA is not implemented. Independent t-tests use Welch when equality cannot
be established. Perfect-fit regression still reports coefficients, but marks
inference unavailable and returns null F/t statistics and p-values, with an empty
confidence interval. Larger sample sizes do not verify residual normality.

### Upload and workload limits

Authenticated files are limited to 25 MB, 50,000 rows, 500 columns, and 1,000,000
cells. Manual creation and edits share the dimension/cell contract. Guest limits
remain 2 MB, 2,000 rows, 50 columns, and 100,000 cells. XLSX expanded contents are
limited to 100 MB for authenticated imports and 10 MB for guests. CSV records must
match their header's field count; XLSX headers and values come from the first sheet.

Transport limits apply before multipart parsing, including chunked requests.
Per worker, at most four dataset mutation/analysis workloads run concurrently;
guest clients have an additional limit of 30 requests per minute per client IP.
Busy responses use HTTP 429 and Retry-After. Blocking guest calculations and
parsing run in the thread pool. Cross-tabulation supports at most 100 categories
per variable; ANOVA supports at most 50 groups. Production proxy settings must
preserve trusted client IPs; configure an edge-wide quota if deploying multiple
workers/instances. Per-worker controls do not establish a global quota.

### Database security and PDF storage

Run `alembic upgrade head` before starting the updated backend. Migration
`0002_report_storage_security` adds durable report bytes and enables RLS on the
six internal application tables, revoking direct table access from PUBLIC,
anon, and authenticated. FastAPI's database role must own the tables or have
BYPASSRLS; browser clients access application data through FastAPI only.
`python scripts/verify_database_security.py` checks the configured project's
migration, RLS flags, role compatibility, and Data API grants without reading
research records.

New PDFs default to PostgreSQL storage (`REPORT_STORAGE=database`) and are part of
database backups. Legacy local reports still download through the protected API.
After migrating, run `python scripts/migrate_report_files.py --copy` on the host
with the original PDFs to copy them into the database while retaining originals.
The command reports missing files rather than silently discarding them.
Its optional `--remove-originals` flag removes only files verified against their
stored database content. Configure a durable shared volume if choosing filesystem
mode instead. Deleting datasets removes their PDF records and legacy files; file
deletion is restored if the database transaction fails.

Generated research PDFs are ignored by Git. The previously tracked local PDF is
removed from the index while its local copy is retained; this does not erase old
Git history. The workspace now uses Datasets consistently, and the legacy
`/#/projects` URL opens the dataset library.

## Available analysis methods

The workspace can run descriptive statistics, cross-tabulation, Chi-Square, one-sample t-tests, independent t-tests, paired t-tests, one-way ANOVA, simple linear regression, and multiple linear regression through the existing FastAPI routes. Dataset variable types and method-specific data conditions are checked by the backend. Successful inferential tests are saved and can be included in PDF reports. The public Quick Analyzer at `/#/quick-analyzer` uses the same calculation services without sign-in. Guest files are limited to 2 MB, 2,000 rows, and 50 columns; each request uses an isolated in-memory database, so guest datasets and results are not saved to the workspace. Guests can download the current result as JSON.

Select one, two, or multiple variables for recommendations, then assign the roles required by the selected method. Multiple linear regression supports one numerical outcome (dependent variable) and 2–10 distinct numerical predictors (independent variables). It uses complete rows across all selected variables, reports the excluded-row count, and requires at least `predictor_count + 2` complete observations. Constant or redundant predictors and a constant outcome are rejected. Results include coefficients, standard errors, t-tests, confidence intervals, VIF, R-squared, adjusted R-squared, an overall F-test, and a residual-versus-fitted plot. Exact fits retain the coefficients while marking inference unavailable. Residual assumptions and generalization still need research judgment; categorical predictors and automatic variable selection are not included.

Saved analysis panels offer **Download PDF**, both immediately after an inferential analysis and in Saved Results. `GET /api/datasets/{dataset_id}/analysis/results/{result_id}/pdf` exports only that saved calculation, its metadata, notes, and stored regression plot where available. It checks dataset ownership and result membership, creates no report-library record, and never replaces saved results with statistics from the current dataset. Older or unverified results remain downloadable with an explicit historical-result notice.

