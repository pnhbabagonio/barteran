#!/usr/bin/env bash
# Barteran quick start - one-shot setup for a fresh clone.
# Usage: bash setup.sh
set -e

if [ -n "${BASH_SOURCE[0]}" ]; then
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
    ROOT="$(pwd)"
fi
cd "$ROOT"

cyan()  { printf "\n\033[36m==> %s\033[0m\n" "$1"; }
ok()    { printf "    \033[32m[ok]\033[0m %s\n" "$1"; }
warn()  { printf "    \033[33m[!]\033[0m  %s\n" "$1"; }
fail()  { printf "    \033[31m[x]\033[0m  %s\n" "$1"; exit 1; }

# 1. Prerequisites
cyan "Checking prerequisites"
PY=$(command -v python3 || command -v python || true)
[ -z "$PY" ] && fail "Python 3.10-3.13 not found on PATH"
ok "$("$PY" --version 2>&1)"
command -v psql >/dev/null || fail "psql not found. Install PostgreSQL 16 and ensure psql is on PATH."
ok "$(psql --version | sed 's/psql (PostgreSQL) /PostgreSQL /')"

# 2. Virtual environment
cyan "Setting up virtual environment"
if [ ! -x "venv/bin/python" ]; then
    "$PY" -m venv venv
    ok "Created venv"
else
    ok "venv already exists - reusing"
fi
# shellcheck disable=SC1091
source venv/bin/activate

# 3. Dependencies
cyan "Installing dependencies"
pip install --upgrade pip --quiet
pip install -r backend/requirements.txt --quiet || fail "pip install failed"
ok "Dependencies installed"

# 4. .env
cyan "Configuring .env"
if [ ! -f .env ]; then
    SECRET=$(python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
    sed "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" .env.example > .env
    ok "Created .env with a generated SECRET_KEY"
else
    ok ".env already exists - leaving it alone"
fi

env_val() { grep -E "^$1=" .env | head -n1 | cut -d= -f2- | tr -d '\r'; }
DB_NAME=$(env_val DB_NAME);        DB_NAME=${DB_NAME:-barteran}
DB_USER=$(env_val DB_USER);        DB_USER=${DB_USER:-barteran_user}
DB_PASS=$(env_val DB_PASSWORD)

if [ -z "$DB_PASS" ] || [ "$DB_PASS" = "choose-a-strong-password" ]; then
    warn "DB_PASSWORD in .env is empty or still the placeholder."
    printf "    Enter a password for '%s': " "$DB_USER"
    read -r new_pass
    [ -z "$new_pass" ] && fail "No password provided."
    # replace the DB_PASSWORD line safely
    tmp=$(mktemp)
    awk -v pw="$new_pass" 'BEGIN{done=0} /^DB_PASSWORD=/{print "DB_PASSWORD=" pw; done=1; next} {print} END{if(!done) print "DB_PASSWORD=" pw}' .env > "$tmp"
    mv "$tmp" .env
    DB_PASS="$new_pass"
    ok "Wrote DB_PASSWORD into .env"
fi

# 5. Database
cyan "Checking PostgreSQL database"
if PGPASSWORD="$DB_PASS" psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT 1;" >/dev/null 2>&1; then
    ok "Database '$DB_NAME' reachable as '$DB_USER'"
else
    warn "Database '$DB_NAME' not reachable as '$DB_USER'"
    echo "    This script will create it. You need the 'postgres' superuser password."
    printf "    Password for 'postgres': "
    read -rs PG_PASS
    echo
    [ -z "$PG_PASS" ] && fail "No postgres password provided."

    PGPASSWORD="$PG_PASS" psql -U postgres -d postgres -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASS';" >/dev/null 2>&1 || true
    PGPASSWORD="$PG_PASS" psql -U postgres -d postgres -c "ALTER USER $DB_USER CREATEDB;" >/dev/null 2>&1 || true
    PGPASSWORD="$PG_PASS" psql -U postgres -d postgres -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" >/dev/null 2>&1 || fail "Could not create database. See docs/SETUP.md."
    PGPASSWORD="$DB_PASS" psql -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT 1;" >/dev/null 2>&1 || fail "Database created but not reachable. Check .env credentials."
    ok "Database '$DB_NAME' created, owned by '$DB_USER'"
fi

# 6. Migrations
cyan "Running migrations"
( cd backend && python manage.py migrate --noinput ) || fail "migrations failed"
ok "Migrations applied"

# 7. Import demo data (skipped if data exists)
cyan "Olist demo data"
PRODUCT_COUNT=$( cd backend && python manage.py shell -c "from app.models import Product; print(Product.objects.count())" 2>/dev/null | tr -d '\r' )
PRODUCT_COUNT=${PRODUCT_COUNT:-0}
if [ "$PRODUCT_COUNT" -gt 0 ] 2>/dev/null; then
    ok "Demo data already present ($PRODUCT_COUNT products) - skipping import"
else
    MISSING=0
    for f in olist_sellers_dataset.csv olist_products_dataset.csv \
             product_category_name_translation.csv olist_orders_dataset.csv \
             olist_order_items_dataset.csv olist_order_reviews_dataset.csv \
             olist_customers_dataset.csv; do
        [ -f "backend/data/raw/$f" ] || MISSING=1
    done
    if [ "$MISSING" -eq 0 ]; then
        printf "    7 Olist CSVs found. Import now? (Y/n) "
        read -r ans
        case "$ans" in
            n|N) warn "Skipped. Later: cd backend && python manage.py import_olist" ;;
            *)   ( cd backend && python manage.py import_olist ); ok "Olist data imported" ;;
        esac
    else
        warn "Olist CSVs not found in backend/data/raw/"
        echo "    Download: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
        echo "    Import later: cd backend && python manage.py import_olist"
    fi
fi

# 8. Superuser
cyan "Admin account"
SU_COUNT=$( cd backend && python manage.py shell -c "from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(is_superuser=True).count())" 2>/dev/null | tr -d '\r' )
SU_COUNT=${SU_COUNT:-0}
if [ "$SU_COUNT" -gt 0 ] 2>/dev/null; then
    ok "Superuser already exists - skipping"
else
    printf "    Create a superuser now? (Y/n) "
    read -r ans
    case "$ans" in
        n|N) warn "Skipped. Later: cd backend && python manage.py createsuperuser" ;;
        *)   ( cd backend && python manage.py createsuperuser ) ;;
    esac
fi

# 9. Done
cat <<'EOF'

===================================================
  Barteran is ready.
===================================================

  Start the server:
    cd backend
    python manage.py runserver

  Open http://127.0.0.1:8000/

  Demo logins (password BarteranDemo!2026):
    vendor1, vendor2, customer1, customer2, customer3

  Docs: README.md, docs/SETUP.md, docs/DEFENSE.md
EOF