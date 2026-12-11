# Entity-Relationship Diagram and 3NF Justification

## 1. Diagram

    USER ||--|| USERPROFILE : has
    USER ||--o| VENDORPROFILE : owns
    VENDORPROFILE ||--o{ PRODUCT : sells
    CATEGORY ||--o{ PRODUCT : classifies
    PRODUCT ||--o{ STOCKMOVEMENT : logs
    USER ||--o| CART : has
    CART ||--o{ CARTITEM : contains
    PRODUCT ||--o{ CARTITEM : in-cart
    USER ||--o{ ORDER : places
    ORDER ||--o{ VENDORORDER : splits-into
    VENDORPROFILE ||--o{ VENDORORDER : fulfils
    VENDORORDER ||--o{ ORDERITEM : contains
    PRODUCT ||--o{ ORDERITEM : purchased-as
    ORDER ||--|| PAYMENT : paid-by
    ORDERITEM ||--o| REVIEW : reviewed-by
    USER ||--o{ REVIEW : writes
    PRODUCT ||--o{ REVIEW : rated-in
    USER ||--o{ AUDITLOG : triggers

## 2. Table descriptions

| Table | Purpose | Key facts |
|---|---|---|
| User | Django auth.User - identity | One UserProfile per user |
| UserProfile | Marketplace role | role in {vendor, customer} |
| VendorProfile | Vendor company | slug is unique natural key |
| Category | Product taxonomy | English names from Olist translation |
| Product | Sellable item | Owned by one vendor; check constraint on price |
| StockMovement | Audit of stock deltas | Append-only |
| Cart | One per customer | Cleared on successful checkout |
| CartItem | Line in cart | Unique per (cart, product) |
| Order | Parent order | One per checkout; reference and external_id unique |
| VendorOrder | Sub-order per vendor | Splitting enforced by checkout service |
| OrderItem | Purchased line | Snapshots unit_price and product_name |
| Payment | Simulated payment | One-to-one with Order |
| Review | Verified purchase review | One-to-one with OrderItem; rating 1-5 |
| AuditLog | Append-only security & admin log | Actor, IP, method, path, status, timestamp |

## 3. Normal form justification

### 1NF - atomic values
Every column is atomic. Repeating groups (items in a cart, items in an order)
are decomposed into CartItem and OrderItem rows.

### 2NF - no partial dependencies
Every table has a single-attribute primary key. Where composite candidate keys
exist (CartItem is unique per cart and product), the primary key is still a
single id column, so 2NF is trivially satisfied.

### 3NF - no transitive dependencies
For every non-prime attribute X and candidate key K: X is functionally
dependent on K, not on any other non-prime attribute.

- **Product**: descriptive fields depend only on Product.id. Category name is
  fetched through the foreign key, never copied.
- **OrderItem**: unit_price and product_name are intentionally stored. They
  are snapshots of the item at the moment of purchase. They are functionally
  dependent on OrderItem.id (this line in this order), not on Product.id.
  If Product.price changes later, OrderItem.unit_price must not change - it
  is a time-varying fact owned by the order line. This is not a 3NF violation
  because the functional dependency runs to OrderItem.id.
- **VendorOrder**: subtotal is derived from its OrderItems but is stored for
  reporting efficiency; it is functionally dependent on VendorOrder.id (the
  aggregate of those items) and is immutable.
- **Review**: product_id and customer_id are functionally dependent on
  order_item_id (a review is of a specific purchased line).
- **StockMovement**: every attribute is a fact about one delta event.
- **AuditLog**: `actor_username` is snapshotted alongside the nullable `actor` FK so historical security records remain readable if a user account is deleted or an unauthenticated login attempt fails; every attribute depends directly on `AuditLog.id`.

### 4. Denormalisation decisions

| Field | Why stored | Why not a violation |
|---|---|---|
| OrderItem.unit_price, product_name | Preserve purchase price/name | Time-varying fact owned by order line |
| VendorOrder.subtotal | Fast analytics | Immutable aggregate of its own items |
| Payment.amount | Immutable record of charge | Same logic as unit_price |

### 5. Average rating: not stored
Product.avg_rating would be derived. We compute it with
annotate(Avg("reviews__rating")) on demand (see views/public.py and
views/api.py). Deliberate choice for 3NF purity: no aggregate is stored, so
no update logic can ever disagree with the truth.

## 4. Indexes

| Index | Purpose |
|---|---|
| Product.is_active | Catalog filter |
| (Product.vendor, is_active) | Vendor dashboard |
| (Product.category, is_active) | Category pages |
| Product.price | Price filter |
| (CartItem.cart, product) unique | One line per product per cart |
| Order.customer, -created_at | My orders |
| Order.status, -created_at | Vendor / admin reporting |
| Order.external_id unique | Idempotent import |
| VendorOrder.vendor, status, -created_at | Vendor order inbox |
| StockMovement.product, -created_at | Stock history |
| Review.product, -created_at | Reviews on product page |
| AuditLog.action, -created_at | Filter security logs by action |
| AuditLog.ip_address, -created_at | Investigate suspicious IP activity |
| AuditLog.actor, -created_at | Audit trail per user |
