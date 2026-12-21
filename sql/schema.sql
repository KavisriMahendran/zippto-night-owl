CREATE INDEX ix_orders ON orders(since_launch, is_night, customer_id);
CREATE INDEX ix_sn ON store_night_costs(store_id, night_date);
CREATE VIEW since_launch_orders AS SELECT * FROM orders WHERE since_launch = 1;
