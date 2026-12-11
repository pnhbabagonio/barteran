# Testing - Automated and Manual

## 1. Automated suite

    cd backend
    python manage.py test

Requires PostgreSQL (the concurrency test relies on row-level locking).

### Test inventory

| File | What it proves |
|---|---|
| tests/test_checkout.py | Per-vendor split, stock decrement, payment, cart clear, rollback on out-of-stock / empty cart / inactive product, price snapshot |
| tests/test_concurrency.py | Three threads race for the last unit; exactly one succeeds, stock never negative |
| tests/test_rbac.py | Anonymous -> login redirect; wrong role -> 403; cross-vendor -> 404; JSON API returns 401/403 |
| tests/test_csrf.py | POST without X-CSRFToken -> 403; with token -> 200 |
| tests/test_api.py | Pagination, search, category filter, price filter, invalid page -> 400; cart add/update/remove, over-stock rejection |
| tests/test_importer.py | Importer creates expected records, is idempotent, errors clearly when CSVs are missing |
| tests/test_security_middleware.py | API & auth rate limiting (429 + headers), anti-spoofing IP check, AuditLog persistence, CRLF sanitization, read-only admin |

### Expected result

    Ran N tests in X.XXXs
    OK

## 2. Manual test cases

### Accounts

| # | Steps | Expected |
|---|---|---|
| M-01 | Open / while logged out | Landing renders with hero, products, categories |
| M-02 | Register as Customer | Redirected to /catalog/ |
| M-03 | Register as Vendor without company | Error "Vendors must provide a company name." |
| M-04 | Register as Vendor with company | Redirected to /vendor/ |
| M-05 | Log in as vendor1 | Redirected to /vendor/ |
| M-06 | Log in as customer1 | Redirected to /catalog/ |
| M-07 | Log in with wrong password | Form error |

### Catalog

| # | Steps | Expected |
|---|---|---|
| M-08 | Open /catalog/ | 12 products, pagination controls |
| M-09 | Search + Apply | Grid refreshes without reload |
| M-10 | Pick a category | Only that category |
| M-11 | Set min=10, max=20 | Only products in range |
| M-12 | Rating filter 4+ | Only products with avg >= 4 |
| M-13 | Filter to nothing | Empty state with guidance |
| M-14 | Clear all filters | Full catalog returns |
| M-15 | Open product detail | Price, stock, reviews, related |
| M-16 | While logged out, click Add to cart | Prompted to log in |

### Cart and checkout

| # | Steps | Expected |
|---|---|---|
| M-17 | Add two products from two vendors | Cart shows both |
| M-18 | Change quantity | Total updates without reload |
| M-19 | Set quantity to 0 | Line disappears |
| M-20 | Set quantity beyond stock | Toast "Only N available." |
| M-21 | Proceed to checkout | Summary with same total |
| M-22 | Submit form | Redirect to order page; stock reduced; cart empty |
| M-23 | Open delivered order | Review button appears |
| M-24 | Submit review | Review appears; button disappears |
| M-25 | Review same item twice | Warned "You already reviewed this item." |

### Vendor

| # | Steps | Expected |
|---|---|---|
| M-26 | Log in as vendor1 | Dashboard with charts |
| M-27 | Change date range + Update | Daily chart redraws |
| M-28 | Open My products | Only own products |
| M-29 | New product, submit valid | Product appears in catalog |
| M-30 | Submit price 0.00 | Form error "must be >= 0.01" |
| M-31 | Deactivate a product | Gone from catalog on refresh |
| M-32 | Adjust stock -5 | Stock drops, movement logged |
| M-33 | Adjust to negative | "Stock cannot become negative." |
| M-34 | Open Orders | Only own sub-orders |
| M-35 | Advance pending -> confirmed -> packed | Each step reflected live |
| M-36 | Invalid transition via curl | 400 Cannot transition |
| M-37 | Cancel packed order | Status cancelled; stock restored |

### RBAC

| # | Steps | Expected |
|---|---|---|
| M-38 | Customer visits /vendor/ | 403 page |
| M-39 | Vendor visits /customer/cart/ | 403 page |
| M-40 | Logged out, visit /vendor/products/ | Redirect to login with ?next= |
| M-41 | Vendor tries to POST delete of another vendor's product | 404 |

### CSRF

| # | Steps | Expected |
|---|---|---|
| M-42 | curl POST /api/cart/add/ with valid JSON, no CSRF header | 403 |

### Admin

| # | Steps | Expected |
|---|---|---|
| M-43 | Superuser at /admin/ | Products, vendors, orders, reviews visible |
| M-44 | Add a category | Appears in catalog filter |

### Responsive / accessibility

| # | Steps | Expected |
|---|---|---|
| M-45 | 375 px wide | No horizontal scrollbar; grid is 2 columns |
| M-46 | 768 px | Grid is 3 columns |
| M-47 | Tab through landing | Focus outline on every link/button |
| M-48 | Tab through login | All fields accessible |
| M-49 | Dev tools Accessibility | Every input has a label |

### Offline

| # | Steps | Expected |
|---|---|---|
| M-50 | Turn off Wi-Fi, reload | CSS / JS / charts still work |

| M-51 | Log in as vendor1, open /vendor/ | Three summary cards show Active products, Low stock, Open orders; low-stock count matches the number of "Low" badges on /vendor/products/ |
### Extra credit - CSV export

| # | Steps | Expected |
|---|---|---|
| M-51 | On `/vendor/` click **Export orders (CSV)** | Browser downloads `barteran-orders-<slug>-<timestamp>.csv`. Open in Excel: header row shows `order_reference, placed_at, ...`, one row per order line, prices in BRL |
| M-52 | Click **Export products (CSV)** | Browser downloads `barteran-products-<slug>-<timestamp>.csv`. Contains every product owned by the logged-in vendor |
| M-53 | While logged out, `curl http://127.0.0.1:8000/api/vendor/export/orders.csv` | 401 JSON error |
| M-54 | Logged in as `customer1`, browse to `/api/vendor/export/orders.csv` | 403 |
| M-55 | Logged in as superuser, browse to `/api/admin/export/orders.csv` | CSV downloads. Contains rows from every vendor (multiple distinct vendor names in the `vendor` column) |

### Extra credit - Rate limiting & security audit log

| # | Steps | Expected |
|---|---|---|
| M-56 | Exceed `RATE_LIMIT_API_READ` on `/api/catalog/filter/` | HTTP 429 JSON error with `Retry-After` and `X-RateLimit-*` headers; `security.rate_limited` row created in `AuditLog` |
| M-57 | Log in with wrong password, or access `/vendor/` as `customer1` | `auth.login_failed` / `security.rbac_denied` logged with IP and timestamp; visible read-only under Django Admin -> `Audit logs` |
