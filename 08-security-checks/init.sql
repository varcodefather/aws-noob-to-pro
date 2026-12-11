CREATE ROLE lab_app LOGIN PASSWORD 'local_lab_app_only';
CREATE TABLE customers (
    customer_id integer PRIMARY KEY,
    display_name text NOT NULL,
    email text NOT NULL
);
INSERT INTO customers (customer_id, display_name, email)
VALUES (42, 'Demo Customer', 'demo@example.invalid');
GRANT CONNECT ON DATABASE security_lab TO lab_app;
GRANT USAGE ON SCHEMA public TO lab_app;
GRANT SELECT ON customers TO lab_app;
