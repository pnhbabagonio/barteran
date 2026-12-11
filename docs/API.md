# Barteran JSON API

Base path: /api/
Auth: session cookie + X-CSRFToken header on every unsafe method.
Error envelope (all endpoints):

    {"error": {"message": "...", "code": 403}}

Fetch clients must include the CSRF token. The `barteranFetch` helper in
templates/base.html does this automatically.

## Public

### GET /api/catalog/filter/

Query parameters (all optional): q, category, min_price, max_price, min_rating, page

Success 200:

    {
      "items": [
        {
          "id": 12,
          "name": "bed_bath_table - 6A4C10",
          "slug": "olist-6a4c10",
          "price": "89.90",
          "category": "Bed Bath Table",
          "vendor": "Vendor 6A4C10",
          "stock": 42,
          "avg_rating": 4.5,
          "review_count": 12
        }
      ],
      "page": 1,
      "page_size": 12,
      "total": 137,
      "has_next": true
    }

Errors: 400 invalid page number.

### GET /api/catalog/categories/

Success 200: {"items": [{"slug": "toys", "name": "Toys"}]}

## Cart (customer only)

401 anonymous, 403 non-customer (enforced by RBAC middleware).

### POST /api/cart/add/

Body: {"product_id": 12, "quantity": 2}

Success 200:

    {
      "message": "Added to cart.",
      "summary": {
        "count": 2,
        "total": "179.80",
        "items": [
          {"id": 5, "product_id": 12, "name": "...", "quantity": 2,
           "unit_price": "89.90", "line_total": "179.80"}
        ]
      }
    }

Errors: 400 invalid JSON / missing fields / stock exceeded. 404 product not
found or inactive.

### POST /api/cart/update/

Body: {"item_id": 5, "quantity": 3}
Setting quantity = 0 removes the line.

### POST /api/cart/remove/

Body: {"item_id": 5}

### GET /api/cart/summary/

Success 200: {"summary": {"count": 0, "total": "0.00", "items": []}}

## Vendor

### POST /api/vendor/products/<pk>/delete/

Deactivates the vendor's own product. No request body.
Success 200: {"message": "Product deactivated."}
Errors: 404 product not found or not owned by the vendor.

### POST /api/vendor/orders/<pk>/status/

Body: {"status": "confirmed"}

Valid transitions:

| From | Allowed |
|---|---|
| pending | confirmed, cancelled |
| confirmed | packed, cancelled |
| packed | shipped, cancelled |
| shipped | delivered |
| delivered | (none) |
| cancelled | (none) |

Success 200: {"message": "Updated.", "status": "confirmed"}
Errors: 400 unknown status, disallowed transition, or stock-restore conflict.

### GET /api/vendor/dashboard/daily/?start=YYYY-MM-DD&end=YYYY-MM-DD

Success 200: {"data": [{"day": "2026-11-10", "total": 1240.5}, ...]}

### GET /api/vendor/dashboard/monthly/

Success 200: {"data": [{"month": "2026-06", "total": 5210.0}, ...]}

### GET /api/vendor/dashboard/top/

Success 200: {"data": [{"id": 12, "name": "...", "revenue": 820.0, "units": 11}]}

### GET /api/vendor/dashboard/status/

Success 200: {"data": [{"status": "pending", "label": "Pending", "count": 3}, ...]}

## HTTP status codes

| Code | Meaning |
|---|---|
| 200 | Success |
| 400 | Validation error |
| 401 | Not authenticated (JSON API) |
| 403 | Wrong role or CSRF failure |
| 404 | Resource not found or not owned by caller |
| 429 | Rate limit exceeded (`Retry-After` and `X-RateLimit-*` headers included) |
| 500 | Unexpected server error |

## Security summary

- CSRF: Django middleware rejects unsafe methods without a valid token.
- XSS: responses are JSON; client uses textContent, never innerHTML.
- RBAC: middleware runs before the view; decorators are a second layer.
- Ownership: vendor/customer resources are scoped by request.user; cross-tenant
  access returns 404 rather than 403 to avoid leaking resource existence.
- Rate limiting: `ApiRateLimitMiddleware` throttles API reads (default 120/min),
  API writes (default 30/min), and auth POSTs (default 15/min) per user/IP,
  emitting `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`,
  and `Retry-After` on 429 responses.
- Security audit log: `SecurityAuditMiddleware` and auth signals record
  admin/vendor actions, exports, login failures, 403 denials, and 429 throttling
  events into `AuditLog` (viewable read-only in Django Admin).

## CSV export (extra credit)

Three GET endpoints stream CSV reports. All responses set
`Content-Disposition: attachment` so browsers save the file instead of
rendering it. User-controlled text cells are prefixed with a single quote
when they start with `=`, `+`, `-`, `@`, tab or carriage return - the
standard OWASP CSV injection mitigation.

### GET /api/vendor/export/orders.csv

**Role:** vendor (own data only).

One row per order line for the vendor's own sub-orders.
Columns: `order_reference, placed_at, customer, status, product_name,
quantity, unit_price, line_total, vendor_subtotal`.

**Errors:** 401 anonymous, 403 non-vendor, 404 vendor profile missing.

### GET /api/vendor/export/products.csv

**Role:** vendor (own data only).

One row per product in the vendor's catalog.
Columns: `slug, name, category, price, stock, low_stock_threshold,
low_stock, is_active, created_at`.

**Errors:** same as above.

### GET /api/admin/export/orders.csv

**Role:** superuser only.

One row per order line across every vendor on the platform.
Columns: `order_reference, placed_at, customer, vendor, status,
product_name, quantity, unit_price, line_total`.

**Errors:** 401 anonymous, 403 non-superuser.
