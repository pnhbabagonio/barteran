#Requires -Version 5.1
<#
.SYNOPSIS
    Barteran quick start - one-shot setup for a fresh clone.

.DESCRIPTION
    Checks prerequisites, creates the venv, installs dependencies, generates
    .env, creates the PostgreSQL database, runs migrations, and prompts to
    import the Olist CSVs and create an admin account. Safe to re-run.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File setup.ps1
#>

$ErrorActionPreference = "Stop"
if ($PSScriptRoot) { $root = $PSScriptRoot }
else { $root = Split-Path -Parent $MyInvocation.MyCommand.Path }
Set-Location $root

function Step   { Write-Host ""; Write-Host "==> $args" -ForegroundColor Cyan }
function Ok     { Write-Host "    [ok] $args" -ForegroundColor Green }
function Warn   { Write-Host "    [!]  $args" -ForegroundColor Yellow }
function Fail   { Write-Host "    [x]  $args" -ForegroundColor Red; exit 1 }

# ---- 1. Prerequisites --------------------------------------------------------
Step "Checking prerequisites"
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) { $pythonCmd = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not $pythonCmd) { Fail "Python not found. Install Python 3.10-3.13 and re-run." }
$pyVer = & $pythonCmd.Source --version 2>&1
if ($pyVer -notmatch '3\.(1[0-3])') {
    Warn "Python $pyVer detected. Barteran supports 3.10-3.13."
}
Ok $pyVer

$psqlCmd = Get-Command psql -ErrorAction SilentlyContinue
if (-not $psqlCmd) {
    Fail "psql not found on PATH. Add 'C:\Program Files\PostgreSQL\16\bin' to PATH and reopen the terminal."
}
Ok ((& psql --version) -replace 'psql \(PostgreSQL\) ', 'PostgreSQL ')

# ---- 2. Virtual environment --------------------------------------------------
Step "Setting up virtual environment"
$venvPython = Join-Path $root "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    & $pythonCmd.Source -m venv venv
    Ok "Created venv"
} else {
    Ok "venv already exists - reusing"
}

# ---- 3. Dependencies ---------------------------------------------------------
Step "Installing dependencies"
& $venvPython -m pip install --upgrade pip --quiet
& $venvPython -m pip install -r (Join-Path $root "backend\requirements.txt") --quiet
if ($LASTEXITCODE -ne 0) { Fail "pip install failed - see output above." }
Ok "Dependencies installed"

# ---- 4. .env -----------------------------------------------------------------
Step "Configuring .env"
$envPath = Join-Path $root ".env"
if (-not (Test-Path $envPath)) {
    $secret = & $venvPython -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
    $template = Get-Content (Join-Path $root ".env.example") -Raw
    $template = $template -replace '(?m)^SECRET_KEY=.*$', "SECRET_KEY=$secret"
    Set-Content -Path $envPath -Value $template -Encoding utf8
    Ok "Created .env with a generated SECRET_KEY"
} else {
    Ok ".env already exists - leaving it alone"
}

# read DB settings from .env
$envLines = Get-Content $envPath
function EnvVal($key, $fallback) {
    $line = $envLines | Where-Object { $_ -match "^$key=" } | Select-Object -First 1
    if ($line) { return ($line -replace "^$key=", '').Trim() } else { return $fallback }
}
$dbName = EnvVal 'DB_NAME' 'barteran'
$dbUser = EnvVal 'DB_USER' 'barteran_user'
$dbPass = EnvVal 'DB_PASSWORD' ''

if ([string]::IsNullOrWhiteSpace($dbPass) -or $dbPass -eq 'choose-a-strong-password') {
    Warn "DB_PASSWORD in .env is empty or still the placeholder."
    $newPass = Read-Host "    Enter a password for '$dbUser' (input visible)" 
    if ([string]::IsNullOrWhiteSpace($newPass)) { Fail "No password provided." }
    (Get-Content $envPath) -replace '(?m)^DB_PASSWORD=.*$', "DB_PASSWORD=$newPass" |
        Set-Content $envPath -Encoding utf8
    $dbPass = $newPass
    Ok "Wrote DB_PASSWORD into .env"
}

# ---- 5. Database -------------------------------------------------------------
Step "Checking PostgreSQL database"
$env:PGPASSWORD = $dbPass
$probe = & psql -U $dbUser -d $dbName -t -c "SELECT 1;" 2>$null
if ($LASTEXITCODE -eq 0 -and "$probe".Trim() -eq "1") {
    Ok "Database '$dbName' reachable as '$dbUser'"
} else {
    Warn "Database '$dbName' not reachable as '$dbUser'"
    Write-Host "    This script will create it. You need the 'postgres' superuser password."
    $secure = Read-Host "    Password for 'postgres'" -AsSecureString
    $pgPass = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
    if ([string]::IsNullOrWhiteSpace($pgPass)) { Fail "No postgres password provided." }

    $env:PGPASSWORD = $pgPass
    & psql -U postgres -d postgres -c "CREATE USER $dbUser WITH PASSWORD '$dbPass';" 2>$null | Out-Null
    & psql -U postgres -d postgres -c "ALTER USER $dbUser CREATEDB;" 2>$null | Out-Null
    & psql -U postgres -d postgres -c "CREATE DATABASE $dbName OWNER $dbUser;" 2>$null | Out-Null
    $env:PGPASSWORD = $dbPass
    $probe2 = & psql -U $dbUser -d $dbName -t -c "SELECT 1;" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Fail "Could not create database. See docs/SETUP.md (troubleshooting)."
    }
    Ok "Database '$dbName' created, owned by '$dbUser'"
}

# ---- 6. Migrations -----------------------------------------------------------
Step "Running migrations"
Push-Location (Join-Path $root "backend")
& $venvPython manage.py migrate --noinput
$migrateOk = $LASTEXITCODE -eq 0
Pop-Location
if (-not $migrateOk) { Fail "migrations failed - see output above." }
Ok "Migrations applied"

# ---- 7. Import demo data (skipped if data already exists) --------------------
Step "Olist demo data"
Push-Location (Join-Path $root "backend")
$productCount = 0
try {
    $productCount = [int](& $venvPython manage.py shell -c "from app.models import Product; print(Product.objects.count())" 2>$null).Trim()
} catch { $productCount = 0 }
Pop-Location

if ($productCount -gt 0) {
    Ok "Demo data already present ($productCount products) - skipping import"
} else {
    $csvDir = Join-Path $root "backend\data\raw"
    $required = @(
        "olist_sellers_dataset.csv","olist_products_dataset.csv",
        "product_category_name_translation.csv","olist_orders_dataset.csv",
        "olist_order_items_dataset.csv","olist_order_reviews_dataset.csv",
        "olist_customers_dataset.csv"
    )
    $missing = $required | Where-Object { -not (Test-Path (Join-Path $csvDir $_)) }
    if ($missing.Count -eq 0) {
        $ans = Read-Host "    7 Olist CSVs found. Import now? (Y/n)"
        if ($ans -notin @('n','N')) {
            Push-Location (Join-Path $root "backend")
            & $venvPython manage.py import_olist
            Pop-Location
            Ok "Olist data imported"
        } else {
            Warn "Skipped. Later: cd backend; python manage.py import_olist"
        }
    } else {
        Warn "Olist CSVs not found in backend\data\raw\"
        Write-Host "    Download: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
        Write-Host "    Import later: cd backend; python manage.py import_olist"
    }
}

# ---- 8. Superuser ------------------------------------------------------------
Step "Admin account"
Push-Location (Join-Path $root "backend")
$suCount = 0
try {
    $suCount = [int](& $venvPython manage.py shell -c "from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(is_superuser=True).count())" 2>$null).Trim()
} catch { $suCount = 0 }
Pop-Location

if ($suCount -gt 0) {
    Ok "Superuser already exists - skipping"
} else {
    $ans = Read-Host "    Create a superuser now? (Y/n)"
    if ($ans -notin @('n','N')) {
        Push-Location (Join-Path $root "backend")
        & $venvPython manage.py createsuperuser
        Pop-Location
    } else {
        Warn "Skipped. Later: cd backend; python manage.py createsuperuser"
    }
}

# ---- 9. Done -----------------------------------------------------------------
Write-Host ""
Write-Host "===================================================" -ForegroundColor Green
Write-Host "  Barteran is ready." -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Start the server:"
Write-Host "    cd backend"
Write-Host "    ..\venv\Scripts\python.exe manage.py runserver"
Write-Host ""
Write-Host "  Open http://127.0.0.1:8000/"
Write-Host ""
Write-Host "  Demo logins (password BarteranDemo!2026):"
Write-Host "    vendor1, vendor2, customer1, customer2, customer3"
Write-Host ""
Write-Host "  Docs: README.md, docs/SETUP.md, docs/DEFENSE.md"
Write-Host ""