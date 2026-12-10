# Data - Source, License and Transformations

## 1. Source

Dataset: Brazilian E-Commerce Public Dataset by Olist
Hosted at: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
License: CC BY-NC-SA 4.0 (Creative Commons Attribution-NonCommercial-ShareAlike)
A free Kaggle account is required to download.

## 2. Files used by import_olist

| File | Purpose |
|---|---|
| olist_sellers_dataset.csv | 20 selected sellers -> VendorProfile |
| olist_products_dataset.csv | Products -> Product |
| product_category_name_translation.csv | English category names -> Category |
| olist_orders_dataset.csv | Orders and timestamps -> Order |
| olist_order_items_dataset.csv | Line items and prices -> OrderItem |
| olist_order_reviews_dataset.csv | Scores and comments -> Review |
| olist_customers_dataset.csv | City/state -> Order.shipping_address and User |

CSVs live in backend/data/raw/, which is gitignored.

## 3. Import procedure

    python manage.py import_olist
    python manage.py import_olist --reset          # wipe olist- rows first
    python manage.py import_olist --csv-dir PATH   # custom folder
The CSVs are read with UTF-8-SIG encoding, which transparently strips the byte order mark that some Kaggle CSV downloads start with.
## 4. Real vs synthetic fields

### Real values

| Field | Source |
|---|---|
| VendorProfile.slug | "olist-" + seller_id (deterministic) |
| Category.name | product_category_name_english column |
| Product.price | Mean of that product's item prices |
| Order.external_id | order_id |
| OrderItem.unit_price | price column |
| OrderItem.quantity | Always 1 (Olist rows are one unit each) |
| Review.rating | review_score column |
| Review.body | review_comment_message column |
| Order.shipping_address | Customer city + state + ZIP prefix |
| Order timestamps | order_purchase_timestamp (shifted) |

### Synthetic values

| Field | Rule | Why |
|---|---|---|
| Product.name | "<Category> - <first 6 chars of product_id>" | Olist has no product names |
| Product.slug | "olist-" + product_id | Stable natural key |
| Product.stock_quantity | Deterministic random 5-200 seeded by product ID | Olist has no stock |
| Product.low_stock_threshold | Deterministic random 3-10 seeded by product ID | Same |
| VendorProfile.company_name | "Vendor <first 6 chars of seller_id>" | Olist has no seller names |
| VendorProfile.description | Template string with city/state | Descriptive flourish |
| Order.reference | "BRT-" + random hex | Human-readable code |
| Payment | Simulated, always succeeded | No card processing |
| Imported user passwords | set_unusable_password() | Real customers must never log in |

### Date shift

Every imported timestamp shifts by a single constant so the newest order in
the imported slice lands roughly three days ago:

    date_shift = (today - 3 days) - max(order_purchase_timestamp in slice)

The shift is constant across all rows, preserving relative order spacing.
StockMovement.created_at uses the current time of the import because Olist
does not record fulfilment times. Documented here.

## 5. Selection strategy

1. Rank sellers by distinct order count.
2. Keep the top 20 sellers.
3. Select up to 8,000 delivered/shipped orders from those sellers.
4. Import only products, items and reviews for those orders.

Keeps database_seed.sql under 10 MB and makes charts readable.

## 6. Attribution

Data source: Brazilian E-Commerce Public Dataset by Olist, hosted on Kaggle
(https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed
CC BY-NC-SA 4.0. Used here for non-commercial, educational purposes only.
Derived files (including database_seed.sql) carry the same license.

## 7. Privacy

The Olist dataset is public and anonymized. Imported customer records receive
unusable passwords so nobody can log in as a real person from the dataset.
Imported reviews keep only comment text and score.

## 8. Regenerating database_seed.sql

    cd backend
    python manage.py import_olist
    cd ..
    python scripts/dump_seed.py

Loads after migrations with:

    psql -U barteran_user -d barteran -f database_seed.sql

Never commit the raw CSVs.

### Files the importer intentionally does not use

The Kaggle dataset ships 9 CSV files. Barteran uses 7 and deliberately
skips the other 2:

| File | Why skipped |
|---|---|
| olist_geolocation_dataset.csv | 1M+ rows of ZIP -> lat/lng. Shipping addresses only need city + state + ZIP prefix. |
| olist_order_payments_dataset.csv | Real payment data (cards, boleto, vouchers). Barteran uses simulated payment inside the ACID checkout transaction, so importing real payment rows would contradict the design (see README assumption #1). The Payment model shape (one-to-one with Order, single method) is also structurally different from Olist's multi-row payment type, so there is nothing to map cleanly.

Both skipped files exist in backend/data/raw/ harmlessly - the importer
just never opens them.
