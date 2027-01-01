
# Testing

Create a disposable test database and run the test suite:

```sh
createdb expense_tracker_pytest
export TEST_DATABASE_URL=postgresql://localhost:5432/expense_tracker_pytest
psql "$TEST_DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/schema.sql
python -m pytest -q tests
```

Before running pytest, confirm this database is disposable. The test fixture truncates its tables.

If the database is only for tests and can be cleared:

```sh
python -m pytest -q tests
```

If you are unsure whether it contains data you need, stop and check first:

```sh
psql "$TEST_DATABASE_URL" -c "SELECT current_database(), current_user;"
psql "$TEST_DATABASE_URL" -c "SELECT count(*) AS users FROM users;"
```
git remote -v
git status --short
git ls-files .env