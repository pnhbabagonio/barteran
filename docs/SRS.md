# Software Requirements Specification - Barteran

Version 1.0 - December 2026

## 1. Scope

Barteran is a multi-vendor B2B e-commerce and inventory SaaS platform.
Vendors manage their own catalogs, stock and orders; buyers shop across
multiple vendors in one cart. The platform handles stock tracking, ACID-safe
checkout, per-vendor order fulfilment, and sales analytics.

**Out of scope:** real payment gateways, multi-currency conversion,
native mobile apps, vendor messaging, returns/refunds beyond cancellation.

## 2. Roles

| Role | Description |
|---|---|
| Anonymous visitor | Browse landing, catalog and product pages |
| Customer | Registered buyer - cart, orders, tracking, reviews |
| Vendor | Registered seller - company profile, products, stock, order fulfilment |
| Superuser | Django admin - categories and platform oversight |

## 3. Functional requirements

### 3.1 Accounts

| ID | Requirement |
|---|---|
| FR-A-01 | Visitors can register as Customer or Vendor |
| FR-A-02 | Vendors must supply a company name during registration |
| FR-A-03 | Passwords use Django PBKDF2 |
| FR-A-04 | Users can log in, log out, change password |
| FR-A-05 | Login redirects vendors to /vendor/, customers to /catalog/ |
| FR-A-06 | Anonymous access to protected pages redirects to login with ?next= |

### 3.2 Vendor catalog

| ID | Requirement |
|---|---|
| FR-V-01 | Vendor can create a product (name, category, price, stock, threshold) |
| FR-V-02 | Vendor can edit their own products |
| FR-V-03 | Vendor can deactivate their own products |
| FR-V-04 | Vendor cannot see or modify another vendor's products |
| FR-V-05 | Product slug is unique |
| FR-V-06 | Deletion is implemented as deactivation (preserves order history) |

### 3.3 Vendor stock

| ID | Requirement |
|---|---|
| FR-V-07 | Every change is written to StockMovement |
| FR-V-08 | Vendor can adjust stock with a signed delta |
| FR-V-09 | Stock cannot become negative |
| FR-V-10 | Dashboard shows low-stock alerts |

### 3.4 Vendor orders

| ID | Requirement |
|---|---|
| FR-V-11 | Vendor sees only their own sub-orders |
| FR-V-12 | Status: pending -> confirmed -> packed -> shipped -> delivered |
| FR-V-13 | Cancellation allowed before shipping; restores stock |
| FR-V-14 | Invalid transitions rejected server-side |
| FR-V-15 | Status changes via Fetch API, reflected live |

### 3.5 Customer browsing

| ID | Requirement |
|---|---|
| FR-C-01 | Catalog search across name, category, vendor |
| FR-C-02 | Filters: category, price range, minimum rating |
| FR-C-03 | Filtering via Fetch API without page reload |
| FR-C-04 | Pagination: 12 products per page |
| FR-C-05 | Loading, empty, error states |
| FR-C-06 | Product page shows avg rating, reviews, related products |

### 3.6 Customer cart and checkout

| ID | Requirement |
|---|---|
| FR-C-07 | Customer has one persistent cart |
| FR-C-08 | Cart may contain products from multiple vendors |
| FR-C-09 | Quantity updates and line removal via Fetch API |
| FR-C-10 | Cart cannot exceed available stock per line |
| FR-C-11 | Checkout runs inside transaction.atomic() with select_for_update() |
| FR-C-12 | Checkout splits into one VendorOrder per vendor |
| FR-C-13 | If any item fails, no stock is decremented and no order created |
| FR-C-14 | OrderItem snapshots unit price and product name |
| FR-C-15 | Payment recorded as succeeded in the same transaction |

### 3.7 Customer orders and reviews

| ID | Requirement |
|---|---|
| FR-C-16 | Customer sees order history with per-vendor tracking |
| FR-C-17 | Customer leaves one review per purchased line |
| FR-C-18 | Rating is 1-5, comment optional |
| FR-C-19 | Reviews cannot be edited or duplicated |

### 3.8 Vendor analytics

| ID | Requirement |
|---|---|
| FR-V-16 | Daily revenue chart with date range |
| FR-V-17 | Monthly revenue chart (last 6 months) |
| FR-V-18 | Top 5 products by revenue |
| FR-V-19 | Order status breakdown |
| FR-V-20 | Charts rendered client-side from JSON endpoints |

### 3.9 Platform

| ID | Requirement |
|---|---|
| FR-P-01 | Admin manages categories |
| FR-P-02 | Admin sees every order, product and vendor |
| FR-P-03 | import_olist loads CSVs idempotently |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Page load < 2 s on localhost |
| NFR-02 | No horizontal scrollbar at 375, 768, 1200+ px |
| NFR-03 | Passwords hashed with PBKDF2 |
| NFR-04 | All writes CSRF-protected |
| NFR-05 | ORM-only queries |
| NFR-06 | JSON errors use {"error": {"message": "...", "code": int}} |
| NFR-07 | Average rating computed with annotations |
| NFR-08 | select_related / prefetch_related to avoid N+1 |
| NFR-09 | Filtering and reporting fields indexed |
| NFR-10 | Works offline (vendored Bootstrap / Chart.js) |
| NFR-11 | Meaningful git messages |
| NFR-12 | .env and backend/data/raw/ never committed |

## 5. Use cases

### UC-01 Vendor publishes a product
Vendor logs in, opens New product, fills in name/category/price/stock,
submits. System validates, generates slug, saves. Product appears in catalog.
Alternate: invalid price -> form re-renders with clear error.

### UC-02 Customer shops across vendors and checks out
Customer logs in, browses catalog, applies filters (no reload), adds two
products from two vendors, opens cart, proceeds to checkout, enters address,
confirms. Checkout runs atomically. Order splits into two VendorOrders.
Alternate: item sold out -> CheckoutError, no stock decremented, cart preserved.

### UC-03 Vendor fulfils an order
Vendor opens Orders, opens pending sub-order, advances status pending ->
confirmed -> packed -> shipped. Each transition validated by the state machine
table and reflected live.

### UC-04 Vendor reviews last month's sales
Vendor opens dashboard. Daily revenue chart, monthly chart, top products and
status breakdown render from four JSON endpoints. Date range refresh updates
the daily chart.

### UC-05 Customer leaves a verified review
Customer opens a delivered sub-order, clicks Review, submits rating and
optional comment. Review is saved against the OrderItem and appears on the
product page. Alternate: already reviewed -> warning.

### UC-06 Visitor browses without an account
Visitor browses landing, catalog and product pages. Adding to cart prompts
login.

## 6. Constraints

- Django 5.2 LTS, PostgreSQL 15+, Python 3.10-3.13
- Django templates, Bootstrap 5, vanilla ES6, Chart.js
- No Node.js, no build step, no React/Vue/jQuery/Tailwind

## 7. Acceptance criteria

- A clean install following docs/SETUP.md reaches a running app
- python manage.py test passes with zero failures
- Every MUST feature of the master prompt is demonstrable
- The demo runs with no internet connection
- All data is credited and every synthetic field is documented
