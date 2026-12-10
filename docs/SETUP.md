> **Fast path:** a setup script automates steps 3-8 below.
> Windows: `powershell -ExecutionPolicy Bypass -File setup.ps1`
> macOS/Linux: `bash setup.sh`
> The manual steps below remain the reference for troubleshooting.
# Barteran - Setup Guide

Full instructions for Windows, macOS and Ubuntu/Debian, plus troubleshooting.

---

## 1. Required software

| Software | Version | Notes |
|---|---|---|
| Python | 3.10 - 3.13 (3.12 recommended) | must include pip and venv |
| PostgreSQL | 15 or newer (16 recommended) | must include psql |
| Git | any recent version | |
| Editor | VS Code recommended | |
| Browser | Chrome, Edge or Firefox | |

---

## 2. Install

### Windows (PowerShell)

    winget install Python.Python.3.12
    winget install PostgreSQL.PostgreSQL.16
    winget install Git.Git

Open a new terminal afterwards. If `psql` is not found, add
`C:\Program Files\PostgreSQL\16\bin` to your user PATH via
System Properties -> Environment Variables, then reopen the terminal.

### macOS (Homebrew)

    brew install python@3.12 postgresql@16 git
    brew services start postgresql@16

### Ubuntu / Debian

    sudo apt update
    sudo apt install python3 python3-venv python3-pip postgresql postgresql-contrib libpq-dev git
    sudo systemctl enable --now postgresql

Verify: `python --version`, `psql --version`, `git --version`.

---

## 3. Create the database

In psql as the postgres superuser:

    CREATE USER barteran_user WITH PASSWORD 'choose-a-strong-password';
    ALTER USER barteran_user CREATEDB;
    CREATE DATABASE barteran OWNER barteran_user;

The `CREATEDB` grant is required by Django's test runner.

---

## 4. Project and virtual environment

    git clone <your-repo-url> barteran
    cd barteran
    python -m venv venv
    venv\Scripts\activate          # or: source venv/bin/activate
    pip install --upgrade pip
    pip install -r backend/requirements.txt

If PowerShell blocks activation:

    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

Reopen PowerShell and try again.

---

## 5. Configure .env

    cp .env.example .env

Generate a secret key:

    python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

Paste into SECRET_KEY in .env. Set DB_PASSWORD to the password you chose above.

---

## 6. Migrate and create an admin

    cd backend
    python manage.py migrate
    python manage.py createsuperuser

---

## 7. Load data (one option)

### Option A - Olist CSVs

1. Download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. Unzip these 7 files into backend/data/raw/:
   - olist_sellers_dataset.csv
   - olist_products_dataset.csv
   - product_category_name_translation.csv
   - olist_orders_dataset.csv
   - olist_order_items_dataset.csv
   - olist_order_reviews_dataset.csv
   - olist_customers_dataset.csv
3. Run:

    python manage.py import_olist

### Option B - prepared seed

    psql -U barteran_user -d barteran -f ../database_seed.sql

Never run both against the same database.

---

## 8. Test and run

    python manage.py test
    python manage.py runserver

Open http://127.0.0.1:8000

---

## 9. First commit

    git add .
    git status              # .env and backend/data/raw/ must NOT appear
    git commit -m "chore: initial project setup"

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `psql` not recognized | PostgreSQL bin not on PATH | Add `C:\Program Files\PostgreSQL\16\bin` to PATH, reopen terminal |
| password authentication failed | .env credentials wrong | Match DB_USER / DB_PASSWORD to CREATE USER |
| role does not exist | User not created | Re-run CREATE USER |
| permission denied for schema public | DB not owned by user | `ALTER DATABASE barteran OWNER TO barteran_user;` |
| permission denied to create database (tests) | Missing CREATEDB | `ALTER USER barteran_user CREATEDB;` |
| psycopg install errors | Python version or missing build deps | Use psycopg[binary], upgrade pip, ensure 3.10-3.13 |
| port 5432 in use / connection refused | PostgreSQL not running | Windows: services.msc. macOS: brew services start postgresql@16. Ubuntu: sudo systemctl start postgresql |
| PowerShell blocks activate | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| static files / charts 404 | static/vendor missing | See static/vendor/README.md and re-download |
| import_olist says missing CSVs | Wrong folder | backend/data/raw/ - case-sensitive |
| manage.py check shows W004 | static/ folder missing | Create static/ and re-run |
| manage.py check shows ModuleNotFoundError app.views | Views not created yet | Complete Phase 9c |
| manage.py test fails with relation does not exist | Migrations not applied | `python manage.py migrate` |
| CSRF verification failed on fetch | X-CSRFToken header missing | Use the `barteranFetch` helper from base.html |
| import_olist fails with KeyError 'product_category_name' | CSV has a UTF-8 BOM | The importer reads UTF-8-SIG; if the error persists the file was edited by an external tool - re-download it from Kaggle |
