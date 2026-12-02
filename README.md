# LabTrack: Laboratory Equipment Failure and Repair Information System

DBMS course project (CD252IA), RV College of Engineering.
Harsha Nyamagouda (1RV24IS044) and Ishan Aditya (1RV24IS050).

LabTrack replaces the paper registers, spreadsheets and messages used to track faulty lab equipment. Lab users report a
failure; the lab incharge assigns it to an in-house technician or a vendor engineer; the technician records the repair,
the spare parts used and the cost; the incharge verifies and closes it. Every step is enforced and audited inside MySQL.
Free-form content (technician notes, diagnostic logs, photos, NLP tags) lives in MongoDB, linked by `failure_id` and `equipment_id`.

| Layer | Technology |
|---|---|
| Relational database | MySQL 8.4: 10 tables in 3NF, 9 triggers, 9 stored procedures, 4 functions, 12 views, FULLTEXT and B-tree indexes |
| Document store | MongoDB 9: `failure_nlp`, `technician_notes`, `diagnostic_logs`, GridFS `photos` |
| API | Python, FastAPI, SQLAlchemy 2 (ORM plus parameterised `text()` SQL), PyMongo |
| Analytics | Pandas: MTBF, MTTR, trends, a "failing more often" watchlist |
| NLP | spaCy rule-based EntityRuler: components, symptoms and fault category from free text |
| Frontend | React 19, Vite, Tailwind CSS 4, Recharts; React Bits components (GradientASCII, Staggered Text, Terminal Replay) |

## Run it on Windows

Prerequisites: Python 3.11+, Node 20+, MySQL 8.4 and MongoDB running locally (this machine has both as Windows services,
`MySQL84` and `MongoDB`).

1. Copy `.env.example` to `.env` and set the passwords.
2. Double-click **`run.bat`**.

On the first run it creates the Python environment, builds the database (`scripts/setup_db.py`), loads two years of
sample data (`scripts/seed.py`), installs the frontend and opens http://localhost:5173.

All seeded accounts use the password **`LabTrack@2026`**. The sign-in page lists one sample account per role.
These are demo credentials for a local database only.

Useful commands (from the project root):

```powershell
backend\.venv\Scripts\python.exe scripts\seed.py --force      # rebuild schema and reseed
backend\.venv\Scripts\python.exe scripts\smoke_test.py        # end-to-end workflow test (API must be running)
```

If MySQL isn't installed yet: `winget install Oracle.MySQL`, then run `scripts\install_mysql_service.ps1` as administrator.
It initialises the data directory, registers the `MySQL84` service and sets the root password from `.env`.

## What to look at (DBMS features)

- **Database page.** A live ER/schema diagram read from `information_schema`, with per-table columns, keys, CHECK constraints,
  indexes and a 3NF note. It also has a data browser for every table and view, the source of every trigger, procedure,
  function and view, the MongoDB collections with sample documents, and the trigger-written audit log.
- **SQL drawer.** Present on every screen. It shows the exact SQL statements MySQL ran for that screen, with bound values,
  timings and row counts.
- **Query lab.** Twenty prepared queries: joins, GROUP BY/HAVING, subqueries, CTEs, the window functions LAG, RANK and
  ROW_NUMBER, ROLLUP, anti-joins, self-joins, a pivot, FULLTEXT search, and procedures with cursors. Each one runs
  read-only and shows its result and its `EXPLAIN FORMAT=TREE` plan.
- **Rules.** Thirteen statements that try to break the data: UNIQUE, FK, RESTRICT, CHECK, and four triggers, plus one
  cascade. Each runs inside a transaction that is always rolled back, and shows MySQL's actual error.

## Database files

| File | Contents |
|---|---|
| `database/01_schema.sql` | Tables, PK/FK/UNIQUE/CHECK constraints, indexes |
| `database/02_routines.sql` | Functions, triggers, stored procedures (uses `DELIMITER`) |
| `database/03_views.sql` | Views used by the app and the dashboards |
| `database/04_showcase_queries.sql` | The 20 showcase queries, plus write examples for Workbench |

All four files run as-is in MySQL Workbench or the `mysql` client.

### Schema notes: extensions to the SRS schema

The SRS relations are implemented with exactly the names given in the SRS. Three additions were needed to meet
requirements stated in the SRS itself:

- `Users.password_hash`: sign-in (SRS 4.4, role-based access). It stores bcrypt hashes.
- `Technicians.user_id`: lets a technician sign in and see their own jobs.
- `Failure_Audit`: the audit trail of who reported, assigned and closed each failure (SRS 4.4). It is filled only by
  triggers. The acting user comes from the session variable `@app_user_id`, which the API sets on every request.

`downtime_days` is derived (`completion_date − start_date`, function `fn_downtime_days`) and never stored.
`repair_cost` is the service or labour charge. Parts cost is computed from `Repair_Parts × Spare_Parts.unit_cost`.

### Security

- Passwords are bcrypt-hashed; sessions use JWT.
- Every endpoint checks the role, and incharges can act only on their own labs.
- The API connects as `labtrack_app`, which has only SELECT, INSERT, UPDATE, DELETE and EXECUTE privileges. Schema
  changes need root.
- All SQL uses bound parameters. Table names in the data browser are checked against `information_schema` before use.
- Vendor and technician contact details are returned only to incharges and admins.

## Deployment

The API serves the built frontend itself (`frontend/dist`), so production is one web process plus the two databases.
All settings come from environment variables (see `.env.example`):

```powershell
cd frontend; npm run build; cd ..
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

On a hosted MySQL, leave `MYSQL_ROOT_PASSWORD` empty, set `DATABASE_URL` (and `MYSQL_SSL=1` if TLS is required), then
run `scripts/setup_db.py` and `scripts/seed.py` once. The account needs permission to create triggers and routines
(managed services usually need `log_bin_trust_function_creators=1`).
