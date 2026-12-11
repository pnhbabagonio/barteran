# Barteran

> **Where vendors and buyers meet.**

Barteran is a multi-vendor B2B e-commerce and inventory SaaS platform built
with Django 5.2 and PostgreSQL 16. Independent vendors manage their own
catalogs, stock and orders; retail buyers shop across every vendor from a
single cart. The platform provides stock tracking, ACID checkout and sales
analytics.

Built as an ICT 07 (Web Design and Development) senior project.

Created By:
- BABAGONIO PHILIP NEEL
- SABANDO, NELANN LLOYD

---

## Quick start

If you are cloning this repo for the first time and just want to see it running, run the setup script. It checks prerequisites, creates the virtual environment, installs dependencies, generates `.env`, creates the PostgreSQL database, runs migrations, and prompts you to import the Olist demo data and create an admin account. The script is idempotent - re-running it skips work that is already done.

**Windows (PowerShell):**

    powershell -ExecutionPolicy Bypass -File setup.ps1

**macOS / Linux:**

    bash setup.sh

When it finishes, start the server:

    cd backend
    python manage.py runserver

Open http://127.0.0.1:8000/ and log in with one of the demo accounts below.

Full manual steps - including how to install PostgreSQL from scratch - are in the Setup section further down and in docs/SETUP.md.

---
## Features

### For vendors

- Company profile created automatically at vendor registration
- Product catalog: create, edit, deactivate, inline delete
- Stock management with full StockMovement history and low-stock alerts
- Incoming order processing per vendor sub-order
  (pending -> confirmed -> packed -> shipped -> delivered)
- Dashboard summary cards: active products, low-stock count, open orders
- One-click CSV export of orders and products
- Revenue dashboard (daily / monthly, date range) rendered with Chart.js
- Top products and order status breakdown charts

### For customers

- Live catalog search and filtering (category, price, rating) via Fetch API
- Product detail pages with average ratings and reviews
- Persistent multi-item cart spanning multiple vendors
- Checkout with simulated payment
- Order history and per-vendor tracking
- Verified-purchase reviews only (one review per purchased line)

### For the platform

- Role-based access control (Customer / Vendor / Superuser)
- API rate limiting (HTTP 429 throttling) and append-only `AuditLog` security middleware
- ACID checkout with select_for_update() - never oversells
- Full JSON API with a consistent error format
- Landing page, brand identity and responsive mobile-first design
- Django admin for category and platform oversight

---

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS |
| Database | PostgreSQL 16 |
| Frontend | Django templates, Bootstrap 5, vanilla ES6 + Fetch API |
| Charts | Chart.js 4 |
| Data | Olist Brazilian E-Commerce Public Dataset (Kaggle) |

No React, Vue, jQuery, Tailwind or Node.js toolchain is used. Bootstrap and
Chart.js are committed locally to `static/vendor/` so the demo works offline.

---

## Screenshots

### Landing page
![Landing page](docs/screenshots/01-landing.png)

### Catalog with live filters
![Catalog with filters](docs/screenshots/02-catalog.png)

### Product detail
![Product detail](docs/screenshots/03-product-detail.png)

### Multi-vendor cart
![Multi-vendor cart](docs/screenshots/04-cart.png)

### Checkout confirmation
![Checkout confirmation](docs/screenshots/05-order-confirmation.png)

### Vendor dashboard with CSV export buttons
![Vendor dashboard](docs/screenshots/06-vendor-dashboard.png)

### Vendor products
![Vendor products](docs/screenshots/07-vendor-products.png)

### Vendor order detail
![Vendor order detail](docs/screenshots/08-vendor-order-detail.png)

### Customer order tracking
![Customer order tracking](docs/screenshots/09-customer-order-detail.png)

### Django admin
![Django admin](docs/screenshots/10-admin.png)

---

## Setup - Windows, macOS and Ubuntu/Debian

The full sequence is below. `docs/SETUP.md` contains the same steps with an
extended troubleshooting section.

### 1. Required software

| Software | Version | Notes |
|---|---|---|
| Python | 3.10 - 3.13 (3.12 recommended) | must include pip and venv |
| PostgreSQL | 15 or newer (16 recommended) | must include psql command line tool |
| Git | any recent version | |
| Editor | VS Code recommended | |
| Browser | Chrome, Edge or Firefox | |
| Optional | pgAdmin | included with the Windows PostgreSQL installer |

### 2. Install commands

**Windows (PowerShell):**

    winget install Python.Python.3.12
    winget install PostgreSQL.PostgreSQL.16
    winget install Git.Git

Then **open a new terminal** so PATH updates. If `psql` is not found, add
`C:\Program Files\PostgreSQL\16\bin` to your user PATH via
System Properties -> Environment Variables, then reopen the terminal.

**macOS (Homebrew):**

    brew install python@3.12 postgresql@16 git
    brew services start postgresql@16

**Ubuntu / Debian:**

    sudo apt update
    sudo apt install python3 python3-venv python3-pip postgresql postgresql-contrib libpq-dev git
    sudo systemctl enable --now postgresql

### 3. Verify installations

    python --version      (python3 on macOS/Linux)
    pip --version
    psql --version
    git --version

### 4. Create the database

Open psql as the postgres superuser:

- Windows / macOS: `psql -U postgres`
- Ubuntu: `sudo -u postgres psql`

Then run:

    CREATE USER barteran_user WITH PASSWORD 'choose-a-strong-password';
    ALTER USER barteran_user CREATEDB;
    CREATE DATABASE barteran OWNER barteran_user;
    \q

The CREATEDB grant is required because Django's test runner creates a
temporary test database. `OWNER barteran_user` avoids
"permission denied for schema public" later.

### 5. Create the project and virtual environment

    git clone <your-repo-url> barteran
    cd barteran

    python -m venv venv
    venv\Scripts\activate          # Windows
    source venv/bin/activate       # macOS / Linux

If PowerShell blocks activation, run once and reopen PowerShell:

    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

### 6. Install dependencies

    pip install --upgrade pip
    pip install -r backend/requirements.txt

Verify:

    python -c "import django; print(django.get_version())"

Expected: 5.2.x

### 7. Create .env

    cp .env.example .env

Generate a secret key:

    python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

Open `.env` and fill in:

| Key | Value |
|---|---|
| SECRET_KEY | the generated key |
| DEBUG | True (dev) |
| ALLOWED_HOSTS | 127.0.0.1,localhost |
| DB_NAME | barteran |
| DB_USER | barteran_user |
| DB_PASSWORD | the password you chose |
| DB_HOST | 127.0.0.1 |
| DB_PORT | 5432 |
| CURRENCY_CODE | BRL |

### 8. Apply migrations

    cd backend
    python manage.py migrate

### 9. Load demo data (choose ONE option)

**Option A - import the real Olist CSVs (recommended for the defense):**

1. Download the Olist dataset from Kaggle (free login required):
   https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. Unzip the CSVs into `backend/data/raw/`. You need exactly these seven:

   - `olist_sellers_dataset.csv`
   - `olist_products_dataset.csv`
   - `product_category_name_translation.csv`
   - `olist_orders_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_customers_dataset.csv`

3. Run the importer from `backend/`:

       python manage.py import_olist

The command prints a summary of how many sellers, orders and products were
imported, and creates the demo accounts listed below. It is idempotent: running
it twice does not duplicate data. Pass `--reset` to wipe olist-prefixed rows
first.

**Option B - load the prepared seed:**

    psql -U barteran_user -d barteran -f ../database_seed.sql

Never run both options against the same database. If you switch, drop and
recreate the database and re-run migrations.

### 10. Optional - regenerate database_seed.sql

After a successful import, run from the project root:

    python scripts/dump_seed.py

This overwrites `database_seed.sql` with a pg_dump of your local database.

### 11. Create an admin account

    python manage.py createsuperuser

### 12. Run the tests

    python manage.py test

The concurrency test relies on PostgreSQL row-level locking, so it will not
pass on SQLite.

### 13. Start the server

    python manage.py runserver

Open http://127.0.0.1:8000

### 14. First commit

    cd ..
    git add .
    git status                # .env and backend/data/raw/ must NOT appear
    git commit -m "chore: initial project setup"

---

## Demo credentials

| Role | Username | Password |
|---|---|---|
| Vendor 1 | vendor1 | BarteranDemo!2026 |
| Vendor 2 | vendor2 | BarteranDemo!2026 |
| Customer 1 | customer1 | BarteranDemo!2026 |
| Customer 2 | customer2 | BarteranDemo!2026 |
| Customer 3 | customer3 | BarteranDemo!2026 |

Create your own superuser with `python manage.py createsuperuser`. No admin
password is shipped.

---

## Data attribution and license

The demo dataset is the **Brazilian E-Commerce Public Dataset by Olist**,
hosted on Kaggle at
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

- License: **CC BY-NC-SA 4.0** (Creative Commons Attribution-NonCommercial-ShareAlike).
- The dataset is used for **non-commercial, educational purposes only**.
- All derived data, including `database_seed.sql` and any CSV extracted from
  it, carries the same license.
- Prices remain in **BRL** (the source currency). The `CURRENCY_CODE` setting
  (default `BRL`) is consumed by the `money` template filter so every price
  in the UI is labelled with the correct currency code.
- Every synthetic or transformed field is listed in
  [`docs/DATA.md`](docs/DATA.md). Highlights: simulated stock quantities,
  generated product names ("Category - short code"), and a single constant
  date shift so the newest imported order sits in the last seven days.
- No real personal data is used. Imported customers receive
  `set_unusable_password()` so nobody can log in as a real Olist customer.

---

## API overview

All endpoints return JSON. Errors use one consistent shape:

    {"error": {"message": "...", "code": <status>}}

| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | /api/catalog/filter/ | public | Filter products (q, category, min/max price, rating, page) |
| GET | /api/catalog/categories/ | public | List categories |
| POST | /api/cart/add/ | customer | Add product to cart |
| POST | /api/cart/update/ | customer | Change quantity of a line |
| POST | /api/cart/remove/ | customer | Remove a line |
| GET | /api/cart/summary/ | customer | Current cart totals |
| POST | /api/vendor/products/<pk>/delete/ | vendor (owner) | Deactivate product |
| POST | /api/vendor/orders/<pk>/status/ | vendor (owner) | Transition status |
| GET | /api/vendor/dashboard/daily/ | vendor | Daily revenue |
| GET | /api/vendor/dashboard/monthly/ | vendor | Monthly revenue |
| GET | /api/vendor/dashboard/top/ | vendor | Top products |
| GET | /api/vendor/dashboard/status/ | vendor | Order status counts |

Full request/response examples in [`docs/API.md`](docs/API.md).

---

## Assumptions

1. **Payment is simulated.** No card details are collected. A `Payment` row
   is created with `status=succeeded` inside the same atomic transaction as
   the order, letting us demonstrate rollback cleanly.
2. **Currency stays in BRL.** Converting Olist prices to PHP would invent
   exchange-rate data we do not have. We keep the source currency and label
   it clearly through the `money` filter and `CURRENCY_CODE` setting.
3. **The date shift is one constant.** `import_olist` shifts every imported
   timestamp by the same delta so that the newest order is roughly three days
   ago. Relative spacing between orders is preserved exactly.
4. **Reviews attach to the first line item of an order.** The Olist dataset
   rates orders, not individual products; Barteran rates products, so we
   attach the review to the first line of the first vendor sub-order for that
   order.
5. **A vendor in Barteran is a seller in Olist.** One seller in the CSV maps
   to one `VendorProfile` with slug `olist-<seller_id>`.
6. **Imported products use category + short code as their name** because the
   Olist dataset has no product names. For example
   `bed_bath_table - 6A4C10`.
7. **Imported customers cannot log in.** Their passwords are set with
   `set_unusable_password()`. Only the five demo accounts (two vendors, three
   customers) are login-ready.
8. **Bootstrap and Chart.js are vendored locally** (see
   `static/vendor/README.md`) so the defense works offline. No CDN fallback.
9. **Deleting a product deactivates it** rather than removing the row, so
   order history stays intact and the `OrderItem` foreign key is safe.
10. **Concurrency relies on PostgreSQL.** SQLite does not implement
    `select_for_update`, so the automated test suite runs against the real
    database.

---

## Known limitations

- Payment is simulated - the `Payment` row is written in the same atomic
  block as the order.
- No email sending (order notifications, password resets beyond Django's
  console backend in development).
- The dashboard shows the last 6 months of monthly revenue; older months
  remain in the database but are hidden from the chart.
- Product images are inline SVG placeholders coloured by category; the Olist
  dataset has no images.
- Import is a full rebuild; incremental refresh is not supported. Use
  `--reset` before re-importing a new CSV.
- Vendor analytics uses live date filtering; a production deployment would
  pre-aggregate for very large datasets.

---

## Documentation

| Document | Purpose |
|---|---|
| [docs/SETUP.md](docs/SETUP.md) | Full environment setup with troubleshooting |
| [docs/SRS.md](docs/SRS.md) | Software Requirements Specification |
| [docs/ERD.md](docs/ERD.md) | Entity-relationship diagram and 3NF justification |
| [docs/API.md](docs/API.md) | Every endpoint with examples |
| [docs/TESTING.md](docs/TESTING.md) | Automated and manual test cases |
| [docs/DEFENSE.md](docs/DEFENSE.md) | Demo script and Q&A |
| [docs/DATA.md](docs/DATA.md) | Dataset source, license and transformations |

---

## License

Source code: **MIT** (see [LICENSE](LICENSE)).

Dataset and anything derived from it: **CC BY-NC-SA 4.0**, non-commercial
use only.



