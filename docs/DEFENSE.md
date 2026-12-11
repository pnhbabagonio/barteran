# Defense Preparation

## 1. 10-minute demo script

**0:00 Landing (30 s)** - "Barteran - where vendors and buyers meet. A
multi-vendor marketplace and inventory SaaS." Show brand, tagline, featured
products, demo accounts printed on page.

**0:30 Anonymous browsing (1 min)** - Open /catalog/. Search (no reload).
Filter category and price. Open a product detail page.

**1:30 Customer flow (2 min)** - Log in as customer1. Add a product from
Vendor A, then one from Vendor B. Cart shows both. Change quantity. Checkout
-> redirect to order page showing the split into two VendorOrders.

**3:30 Vendor flow (2 min)** - Log in as vendor1. Dashboard charts render
from JSON. Change date range. Open an incoming order, advance pending ->
confirmed -> packed. Stock decremented; StockMovement history.

**5:30 ACID (1.5 min)** - Show test_concurrency.py output. Only one of three
threads succeeds on the last unit. Stock lands at exactly 0, never negative.

**7:00 Security (1 min)** - Show git status (no .env). curl POST without
CSRF -> 403. Customer visiting /vendor/ -> 403.

**8:00 Data (1 min)** - Show import_olist output. Product names are synthetic
(category + code). Prices in BRL. Credit Olist / CC BY-NC-SA 4.0.

**9:00 Wrap (1 min)** - Show docs/ERD.md 3NF justification. Show passing
test suite. Close on the pitch.

## 2. Likely questions and answers

### Architecture

**Q1 Why PostgreSQL and not SQLite?**
SQLite lacks row-level locking. Our ACID checkout relies on select_for_update()
to prevent overselling under concurrent load. PostgreSQL gives us that plus
proper transaction isolation and CHECK constraints.

**Q2 Where does the ACID guarantee live?**
@transaction.atomic in services/checkout.py opens one transaction per checkout.
select_for_update() on Product rows serializes concurrent buyers on the same
row. If any step raises, the whole transaction rolls back.

**Q3 Prove it cannot oversell.**
tests/test_concurrency.py. Three threads buy the last unit. Exactly one
succeeds; two get CheckoutError; stock lands at 0, never negative.

**Q4 Why a service layer?**
Views stay thin and testable. Business rules live in services/*.py. Unit
tests hit the service directly without a browser.

### Data model

**Q5 Why does OrderItem store unit_price if it duplicates Product.price?**
It snapshots. If a vendor changes price after a sale, the order history must
still show the paid price. It is a time-varying fact owned by the order line,
not by the product. See docs/ERD.md section 3.

**Q6 Is that a 3NF violation?**
No. unit_price is functionally dependent on OrderItem.id - this line, in
this order, at this moment. Not functionally dependent on Product.id.
Storing a fact about the past is not the same as duplicating a fact about the
present.

**Q7 Why not store average rating on Product?**
It is derived. Storing invites drift bugs. Computing with
annotate(Avg("reviews__rating")) costs one aggregate and is always correct.

**Q8 Explain the VendorOrder split.**
One checkout produces one Order (the customer view) split into one VendorOrder
per vendor. Each vendor only sees their own sub-orders. Keeps the customer
simple while giving vendors ownership of their fulfilment pipeline.

**Q9 Why is Payment one-to-one with Order, not VendorOrder?**
The customer pays once for the whole basket. Per-vendor settlement is out of
scope. The single Payment row represents the whole-order charge.

**Q10 Why are StockMovements immutable?**
Audit trails must be append-only. Editing would allow erasing evidence of
mistakes. StockMovement rows are created, never updated, never deleted by
app code.

### Security

**Q11 How is CSRF mitigated?**
Django's CsrfViewMiddleware is on. Every form has {% csrf_token %}. Every fetch
goes through barteranFetch which sets X-CSRFToken. Missing tokens return 403.

**Q12 Why is CSRF_COOKIE_HTTPONLY = False?**
JavaScript must read the cookie to echo it into X-CSRFToken. That is the
standard Django recommendation. Setting it True would break fetch without
adding security because the cookie is not session-sensitive.

**Q13 How is XSS mitigated?**
Django auto-escapes template variables. We never use |safe on user data.
Client-side, we write with textContent, never innerHTML.

**Q14 How is RBAC enforced?**
Two layers: RoleBasedAccessControlMiddleware runs before the view, and
@require_role / @require_role_html decorators provide defense in depth. The
middleware also handles anonymous -> redirect and JSON errors for /api/.

**Q14b How do rate limiting and audit logging work?**
ApiRateLimitMiddleware enforces fixed-window limits via Django's cache
backend (per authenticated user ID on APIs, and per validated REMOTE_ADDR on
anonymous/auth endpoints—ignoring spoofable X-Forwarded-For unless
TRUST_PROXY_HEADERS=True). SecurityAuditMiddleware and Django auth signals
persist sensitive admin/vendor actions, exports, 403/429 events, and login
failures into an append-only AuditLog table (read-only in Django Admin) with
control-character sanitization against CRLF log injection.

**Q15 Why return 404 instead of 403 for cross-vendor access?**
403 leaks existence. 404 for "not yours" is standard practice. get_object_or_404
with vendor=me gives 404 for free.

**Q16 How are passwords stored?**
Django's default PBKDF2-HMAC-SHA256 with a per-user salt and 600k+ iterations.
Imported customers get set_unusable_password() - their rows exist but cannot
authenticate.

**Q17 Where are secrets stored?**
.env (never committed), loaded via python-dotenv. .env.example lists required
keys. .gitignore excludes .env, backend/data/raw/, venv/, __pycache__.

### Frontend

**Q18 Why Bootstrap and not Tailwind?**
Bootstrap gives a full component library (modals, toasts, grid) with no build
step. Tailwind requires Node, which the project disallows. We vendored Bootstrap
into static/vendor/ so the demo works offline.

**Q19 Where are the three fetch features?**
1. Catalog filtering - static/js/catalog.js (skeleton/empty/error states)
2. Cart quantity update + remove - static/js/cart.js
3. Vendor order status transitions - static/js/vendor_order.js
4. Vendor product inline deletion - templates/vendor/product_list.html
5. Dashboard charts - static/js/vendor.js (4 parallel fetches)

**Q20 Does the catalog work without JavaScript?**
Yes. The /catalog/ view renders the first page server-side. catalog.js
overwrites that grid only if JS is enabled. Progressive enhancement.

### Reporting

**Q21 Why not stored averages?**
One source of truth. See Q7.

**Q22 How does the dashboard stay fast?**
Reports use annotate with TruncDate/TruncMonth and Sum plus select_related.
One query per chart. Indexes in docs/ERD.md section 4 cover the filter columns.

**Q23 Why filter cancelled orders from revenue?**
Revenue is what the vendor actually earns. Cancelled orders either restored
stock or never shipped. Including them would overstate revenue.

### Data

**Q24 Where is the data from and what is synthetic?**
Olist Brazilian E-Commerce Public Dataset on Kaggle, CC BY-NC-SA 4.0. Real:
sellers, products, categories, order items, prices, timestamps, reviews.
Synthetic: product names (category + short code), stock quantities, thresholds,
product and vendor slugs, order references, and one constant date shift so the
newest order is in the last week. Full list in docs/DATA.md.

**Q25 Why BRL if the brand is Filipino?**
The dataset is Brazilian and its prices are in BRL. Converting would require
historical exchange rates we do not have. We keep source currency, label it via
the money filter and CURRENCY_CODE setting, and document why.

**Q26 How is the import idempotent?**
Natural keys. VendorProfile.slug = "olist-<seller_id>",
Product.slug = "olist-<product_id>", Order.external_id = <order_id>. Second
runs hit update_or_create. --reset wipes olist-prefixed rows first.

**Q27 Why is it called Barteran if it uses money?**
The name is from the Filipino idea of barter: direct exchange between people
who trust each other. Barteran embodies that spirit: direct vendor-to-buyer
relationships with a community-market feel. Under the hood, checkout uses
money because money is what lets us build a clean ACID transaction with
row-level stock locking - the technical requirement of this project. The name
is the promise; money is the mechanism.

### Testing

**Q28 How is ACID tested?**
test_checkout.py covers success and rollback; test_concurrency.py covers the
race. A regression that let stock go negative or created an order without
decrementing stock would fail both.

**Q29 How is CSRF tested?**
test_csrf.py uses Client(enforce_csrf_checks=True) - a client that actually
enforces CSRF - and asserts a POST fails without a token and succeeds with one.

**Q30 What is NOT tested?**
Visual regression, JS logic (no JS runner), real payment gateway, and
edge-case CSV parsing beyond "missing file". Documented as known limitations
in the README.

**Q31 You have a signal that creates a UserProfile on User save, but the importer also creates UserProfile rows. Why don't they collide?**

They did - once. The original importer used UserProfile.objects.create()
after User.objects.get_or_create(), so when the signal had already created
the profile the second insert hit the unique constraint. We fixed it by
switching the importer to get_or_create() with role in the defaults. The
signal owns the default role (customer); the importer upgrades the role
only when it needs to. This is a small but real example of why factory
idempotency matters - the same class of bug that test_importer's fixture
hit when two sample orders happened to point at the same seller.
## 3. Backup plan

If the live demo hiccups:
1. Run python manage.py test - green OK proves the backend works.
2. Show services/checkout.py and middleware.py in the editor; both are short
   and answer most technical questions.
3. Show README.md - demo credentials, features, assumptions.
