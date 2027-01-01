
# Club Reimbursement Management

A FastAPI application for managing club reimbursement claims, with a JSON API and a Jinja2 web interface. It stores users, claims, funds, budgets, and claim-status audit history in PostgreSQL.

## Features & roles

- Member sign-up and login; passwords are hashed with Argon2 and API authentication uses JWTs.
- Members can manage their own submitted claims and view their claim history.
- Executives and treasurers can view all claims and budget summaries; only treasurers can record claim outcomes.
- Browse funds and budgets; review claim-status audit history.

## Architecture

```mermaid
flowchart LR
    member["Member"]
    exec["Executive"]
    treasurer["Treasurer"]
    app["FastAPI application<br/>REST API + Jinja2 UI"]
    db[("PostgreSQL<br/>application data")]
    ci["GitHub Actions CI"]
    ci_db[("PostgreSQL 16<br/>isolated CI test database")]

    member -->|Web UI or API| app
    exec -->|Web UI or API| app
    treasurer -->|Web UI or API| app
    app -->|Reads and writes| db
    ci -->|Tests application code| app
    ci -->|Starts test service; applies schema| ci_db
    ci -->|Runs pytest against| ci_db
```

```mermaid
erDiagram
    funds {
        int id PK
        text name UK
        category_type category
    }

    budgets {
        int id PK
        int fund_id FK
        text period
        numeric allocated_amount
    }

    users {
        int id PK
        text name
        text email UK
        text password_hash
        role_type role
        timestamptz created_at
    }

    claims {
        int id PK
        int budget_id FK
        int user_id FK
        numeric amount
        text description
        text receipt_url
        claim_status status
        timestamptz submitted_at
    }

    claim_audit_log {
        int id PK
        int claim_id FK
        claim_status previous_status
        claim_status new_status
        int actor_user_id FK
        timestamptz changed_at
    }

    funds ||--o{ budgets : has
    budgets ||--o{ claims : funds
    users ||--o{ claims : submits
    claims ||--o{ claim_audit_log : records
    users ||--o{ claim_audit_log : acts
```

See [docs/architecture.md](docs/architecture.md) for claim-state and request-sequence diagrams.

## Tech stack

Python 3.13+, FastAPI, Jinja2, PostgreSQL, Psycopg, PyJWT, `pwdlib[argon2]`, pytest, and GitHub Actions.

## Project structure

- `app/` — application setup, authentication, database helpers, schemas, and services.
- `app/routers/` — authentication and claims API endpoints.
- `app/templates/` — Jinja2 pages for sign-up, login, and claims.
- `sql/` — PostgreSQL schema.
- `tests/` — API and claims tests using PostgreSQL.
- `docs/` — project documentation.
- `.github/workflows/` — CI workflow.

## Quickstart

Prerequisites: Python 3.13+ and PostgreSQL.

```bash
git clone https://github.com/Harry-Lin1/expense-tracker.git
cd expense-tracker

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env: set DATABASE_URL and replace the example JWT_SECRET.
set -a
. ./.env
set +a

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/schema.sql
uvicorn app.main:app --reload
```

Open the API documentation at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Testing & CI

Run `python -m pytest -q tests` against a dedicated loopback PostgreSQL test database whose name includes `test`; apply `sql/schema.sql` to it first. The GitHub Actions workflow runs on pushes and pull requests to `main`: it sets up Python 3.13 and PostgreSQL 16, installs requirements, applies and checks the schema, then runs the test suite.


## Architecture details

## Claim state transitions

These are the transitions allowed by the application. The database domain lists the statuses; the service enforces the transitions and actor permissions.

```mermaid
stateDiagram-v2
    [*] --> Submitted : Member creates claim
    Submitted --> Submitted : Member edits claim
    Submitted --> Approved : Treasurer approves
    Submitted --> Rejected : Treasurer rejects
    Submitted --> Withdrawn : Member withdraws
    Approved --> Paid : Treasurer marks paid

    Rejected --> [*]
    Withdrawn --> [*]
    Paid --> [*]
```
