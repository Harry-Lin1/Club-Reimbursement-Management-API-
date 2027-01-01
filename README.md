# Club Reimbursement Management API
CI runs in GitHub Actions (private repo; badge added once public)


A backend application for managing club reimbursement claims. Members can submit and manage their own claims, while executives and treasurers can view claims across the club.

## Features

- User registration and login
- JWT-based authentication and Argon2 password hashing
- Role-based access control (Member, Executive, Treasurer)
- Create, retrieve, update and withdraw reimbursement claims
- Retrieve available club funds
- PostgreSQL database for users, funds, budgets and claims

## Tech Stack

- **Language:** Python
- **Framework:** FastAPI
- **Database:** PostgreSQL
- **Authentication:** JWT, Argon2
- **Database driver:** Psycopg

## Getting Started

### Prerequisites

- Python 3.13+
- PostgreSQL

### Installation

```bash
git clone https://github.com/Harry-Lin1/expense-tracker.git
cd expense-tracker

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Configure the environment variables in `.env`, set up the PostgreSQL database, then start the application:

```bash
uvicorn app.main:app --reload
```

Replace `main:app` if your actual application entry point differs.

API documentation: `http://127.0.0.1:8000/docs`