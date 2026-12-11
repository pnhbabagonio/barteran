-- Barteran sample database seed (PostgreSQL).
-- Load after running `python manage.py migrate`:
--     psql -U barteran_user -d barteran -f ../database_seed.sql
--
-- Demo accounts (password for all: BarteranDemo!2026):
--     Vendors:   vendor1, vendor2
--     Customers: customer1, customer2, customer3
--
-- To replace this with a full Olist Kaggle import:
--     cd backend && python manage.py import_olist --reset && cd .. && python scripts/dump_seed.py

BEGIN;

-- 1. Users (auth_user)
INSERT INTO auth_user (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined) VALUES
(1, 'pbkdf2_sha256$1000000$rZBy8sQN9F9eIbuJoQUOpu$Xv8mp+B86fGcHoDVrRI1XDbKbHlr8ibqYvQBjkrEYAw=', NULL, FALSE, 'vendor1', 'Demo Vendor 1', '', 'vendor1@barteran.test', FALSE, TRUE, '2026-11-01 09:00:00+00'),
(2, 'pbkdf2_sha256$1000000$rZBy8sQN9F9eIbuJoQUOpu$Xv8mp+B86fGcHoDVrRI1XDbKbHlr8ibqYvQBjkrEYAw=', NULL, FALSE, 'vendor2', 'Demo Vendor 2', '', 'vendor2@barteran.test', FALSE, TRUE, '2026-11-01 09:05:00+00'),
(3, 'pbkdf2_sha256$1000000$rZBy8sQN9F9eIbuJoQUOpu$Xv8mp+B86fGcHoDVrRI1XDbKbHlr8ibqYvQBjkrEYAw=', NULL, FALSE, 'customer1', 'Demo Customer 1', '', 'customer1@barteran.test', FALSE, TRUE, '2026-11-02 10:00:00+00'),
(4, 'pbkdf2_sha256$1000000$rZBy8sQN9F9eIbuJoQUOpu$Xv8mp+B86fGcHoDVrRI1XDbKbHlr8ibqYvQBjkrEYAw=', NULL, FALSE, 'customer2', 'Demo Customer 2', '', 'customer2@barteran.test', FALSE, TRUE, '2026-11-02 10:15:00+00'),
(5, 'pbkdf2_sha256$1000000$rZBy8sQN9F9eIbuJoQUOpu$Xv8mp+B86fGcHoDVrRI1XDbKbHlr8ibqYvQBjkrEYAw=', NULL, FALSE, 'customer3', 'Demo Customer 3', '', 'customer3@barteran.test', FALSE, TRUE, '2026-11-02 10:30:00+00');

-- 2. User profiles (app_userprofile)
INSERT INTO app_userprofile (id, role, created_at, user_id) VALUES
(1, 'vendor', '2026-11-01 09:00:00+00', 1),
(2, 'vendor', '2026-11-01 09:05:00+00', 2),
(3, 'customer', '2026-11-02 10:00:00+00', 3),
(4, 'customer', '2026-11-02 10:15:00+00', 4),
(5, 'customer', '2026-11-02 10:30:00+00', 5);

-- 3. Vendor profiles (app_vendorprofile)
INSERT INTO app_vendorprofile (id, company_name, slug, description, is_active, created_at, user_id) VALUES
(1, 'Verde Office Supply Co.', 'verde-office-supply', 'Independent B2B supplier of ergonomic office gear and workspace essentials.', TRUE, '2026-11-01 09:00:00+00', 1),
(2, 'Kanto Packaging & Tech', 'kanto-packaging-tech', 'Wholesale packaging, thermal labels, and point-of-sale accessories.', TRUE, '2026-11-01 09:05:00+00', 2);

-- 4. Categories (app_category)
INSERT INTO app_category (id, name, slug) VALUES
(1, 'Office & Stationery', 'office-stationery'),
(2, 'Electronics & POS', 'electronics-pos'),
(3, 'Packaging & Shipping', 'packaging-shipping'),
(4, 'Furniture & Ergonomics', 'furniture-ergonomics');

-- 5. Products (app_product)
INSERT INTO app_product (id, name, slug, description, price, stock_quantity, low_stock_threshold, is_active, created_at, updated_at, category_id, vendor_id) VALUES
(1, 'Ergonomic Mesh Task Chair', 'ergonomic-mesh-task-chair', 'Breathable lumbar-support office chair rated for 8-hour workdays.', 349.00, 18, 5, TRUE, '2026-11-03 08:00:00+00', '2026-11-03 08:00:00+00', 4, 1),
(2, 'Aluminum Laptop Riser Stand', 'aluminum-laptop-riser-stand', 'Foldable anodized aluminum stand for 11-17 inch laptops.', 79.50, 4, 5, TRUE, '2026-11-03 08:15:00+00', '2026-11-03 08:15:00+00', 4, 1),
(3, 'A4 Recycled Copy Paper (5-Ream Box)', 'a4-recycled-copy-paper-box', '2,500 sheets of 80gsm bright white recycled office paper.', 64.00, 42, 10, TRUE, '2026-11-03 08:30:00+00', '2026-11-03 08:30:00+00', 1, 1),
(4, 'Refillable Whiteboard Marker Pack (12x)', 'refillable-whiteboard-marker-12x', 'Low-odor chisel-tip dry erase markers in assorted colors.', 24.90, 3, 6, TRUE, '2026-11-03 08:45:00+00', '2026-11-03 08:45:00+00', 1, 1),
(5, 'USB-C 8-in-1 Docking Hub', 'usb-c-8-in-1-docking-hub', '4K HDMI, Gigabit Ethernet, SD/TF, and 100W PD pass-through.', 129.00, 25, 5, TRUE, '2026-11-04 09:00:00+00', '2026-11-04 09:00:00+00', 2, 1),
(6, 'Direct Thermal Shipping Labels (1000 Roll)', 'direct-thermal-shipping-labels-1000', '4x6 inch perforated weather-resistant labels for thermal printers.', 38.00, 60, 10, TRUE, '2026-11-04 09:15:00+00', '2026-11-04 09:15:00+00', 3, 2),
(7, 'Corrugated Mailer Boxes 25x20x10cm (50-Pack)', 'corrugated-mailer-boxes-50-pack', 'Heavy-duty kraft E-flute shipping cartons for e-commerce fulfillment.', 95.00, 30, 8, TRUE, '2026-11-04 09:30:00+00', '2026-11-04 09:30:00+00', 3, 2),
(8, '2D Wireless Barcode Scanner', '2d-wireless-barcode-scanner', '2.4GHz USB + Bluetooth QR/EAN barcode scanner with charging cradle.', 185.00, 2, 4, TRUE, '2026-11-04 09:45:00+00', '2026-11-04 09:45:00+00', 2, 2),
(9, '80mm Thermal Receipt Printer', '80mm-thermal-receipt-printer', 'High-speed auto-cutter POS receipt printer with USB & LAN.', 260.00, 14, 4, TRUE, '2026-11-05 10:00:00+00', '2026-11-05 10:00:00+00', 2, 2),
(10, 'Clear Acrylic Packing Tape (12 Rolls)', 'clear-acrylic-packing-tape-12', '48mm x 100m industrial-grade carton sealing tape.', 44.50, 50, 10, TRUE, '2026-11-05 10:15:00+00', '2026-11-05 10:15:00+00', 3, 2);

-- 6. Stock movements (app_stockmovement)
INSERT INTO app_stockmovement (id, quantity_delta, reason, note, created_at, created_by_id, product_id) VALUES
(1, 20, 'restock', 'Initial warehouse stock', '2026-11-03 08:00:00+00', 1, 1),
(2, -2, 'sale', 'Order BRT-DEMO100001', '2026-12-01 11:00:00+00', 3, 1),
(3, 15, 'restock', 'Initial warehouse stock', '2026-11-04 09:45:00+00', 2, 8),
(4, -1, 'sale', 'Order BRT-DEMO100001', '2026-12-01 11:00:00+00', 3, 8);

-- 7. Orders (app_order)
INSERT INTO app_order (id, reference, external_id, status, shipping_address, total, created_at, updated_at, customer_id) VALUES
(1, 'BRT-DEMO100001', NULL, 'completed', '120 Ayala Ave, Makati, Metro Manila 1226', 959.00, '2026-12-01 11:00:00+00', '2026-12-03 16:00:00+00', 3),
(2, 'BRT-DEMO100002', NULL, 'paid', '45 Ortigas Center, Pasig, Metro Manila 1605', 385.00, '2026-12-06 14:20:00+00', '2026-12-06 14:20:00+00', 4),
(3, 'BRT-DEMO100003', NULL, 'paid', '88 IT Park, Cebu City 6000', 226.00, '2026-12-09 09:45:00+00', '2026-12-09 09:45:00+00', 5);

-- 8. Vendor sub-orders (app_vendororder)
INSERT INTO app_vendororder (id, status, subtotal, created_at, updated_at, order_id, vendor_id) VALUES
(1, 'delivered', 698.00, '2026-12-01 11:00:00+00', '2026-12-03 16:00:00+00', 1, 1),
(2, 'delivered', 261.00, '2026-12-01 11:00:00+00', '2026-12-03 15:30:00+00', 1, 2),
(3, 'shipped', 129.00, '2026-12-06 14:20:00+00', '2026-12-07 10:00:00+00', 2, 1),
(4, 'packed', 256.00, '2026-12-06 14:20:00+00', '2026-12-07 11:00:00+00', 2, 2),
(5, 'pending', 143.50, '2026-12-09 09:45:00+00', '2026-12-09 09:45:00+00', 3, 1),
(6, 'confirmed', 82.50, '2026-12-09 09:45:00+00', '2026-12-09 12:00:00+00', 3, 2);

-- 9. Order items (app_orderitem)
INSERT INTO app_orderitem (id, product_name, unit_price, quantity, product_id, vendor_order_id) VALUES
(1, 'Ergonomic Mesh Task Chair', 349.00, 2, 1, 1),
(2, '2D Wireless Barcode Scanner', 185.00, 1, 8, 2),
(3, 'Direct Thermal Shipping Labels (1000 Roll)', 38.00, 2, 6, 2),
(4, 'USB-C 8-in-1 Docking Hub', 129.00, 1, 5, 3),
(5, '80mm Thermal Receipt Printer', 260.00, 1, 9, 4),
(6, 'Aluminum Laptop Riser Stand', 79.50, 1, 2, 5),
(7, 'A4 Recycled Copy Paper (5-Ream Box)', 64.00, 1, 3, 5),
(8, 'Clear Acrylic Packing Tape (12 Rolls)', 44.50, 1, 10, 6),
(9, 'Direct Thermal Shipping Labels (1000 Roll)', 38.00, 1, 6, 6);

-- 10. Payments (app_payment)
INSERT INTO app_payment (id, amount, method, status, reference, created_at, order_id) VALUES
(1, 959.00, 'simulated', 'succeeded', 'SIM-BRT-DEMO100001', '2026-12-01 11:00:00+00', 1),
(2, 385.00, 'simulated', 'succeeded', 'SIM-BRT-DEMO100002', '2026-12-06 14:20:00+00', 2),
(3, 226.00, 'simulated', 'succeeded', 'SIM-BRT-DEMO100003', '2026-12-09 09:45:00+00', 3);

-- 11. Verified purchase reviews (app_review)
INSERT INTO app_review (id, rating, body, created_at, customer_id, order_item_id, product_id) VALUES
(1, 5, 'Very sturdy lumbar support for our whole engineering team.', '2026-12-04 09:10:00+00', 3, 1, 1),
(2, 4, 'Pairs quickly over Bluetooth and reads damaged barcodes well.', '2026-12-04 09:15:00+00', 3, 2, 8),
(3, 5, 'Sharp print contrast and peels cleanly off the roll.', '2026-12-04 09:20:00+00', 3, 3, 6);

-- Reset PostgreSQL primary key sequences so new inserts continue cleanly
SELECT setval(pg_get_serial_sequence('auth_user', 'id'), COALESCE((SELECT MAX(id) FROM auth_user), 1));
SELECT setval(pg_get_serial_sequence('app_userprofile', 'id'), COALESCE((SELECT MAX(id) FROM app_userprofile), 1));
SELECT setval(pg_get_serial_sequence('app_vendorprofile', 'id'), COALESCE((SELECT MAX(id) FROM app_vendorprofile), 1));
SELECT setval(pg_get_serial_sequence('app_category', 'id'), COALESCE((SELECT MAX(id) FROM app_category), 1));
SELECT setval(pg_get_serial_sequence('app_product', 'id'), COALESCE((SELECT MAX(id) FROM app_product), 1));
SELECT setval(pg_get_serial_sequence('app_stockmovement', 'id'), COALESCE((SELECT MAX(id) FROM app_stockmovement), 1));
SELECT setval(pg_get_serial_sequence('app_order', 'id'), COALESCE((SELECT MAX(id) FROM app_order), 1));
SELECT setval(pg_get_serial_sequence('app_vendororder', 'id'), COALESCE((SELECT MAX(id) FROM app_vendororder), 1));
SELECT setval(pg_get_serial_sequence('app_orderitem', 'id'), COALESCE((SELECT MAX(id) FROM app_orderitem), 1));
SELECT setval(pg_get_serial_sequence('app_payment', 'id'), COALESCE((SELECT MAX(id) FROM app_payment), 1));
SELECT setval(pg_get_serial_sequence('app_review', 'id'), COALESCE((SELECT MAX(id) FROM app_review), 1));

COMMIT;
