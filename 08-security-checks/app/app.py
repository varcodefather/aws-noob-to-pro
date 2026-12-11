import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

import psycopg


def connect():
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        dbname=os.environ.get("DB_NAME", "security_lab"),
        user=os.environ.get("DB_USER", "lab_app"),
        password=os.environ.get("DB_PASSWORD", "local_lab_app_only"),
    )


def lookup(customer_id=42):
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT customer_id, display_name, email FROM customers WHERE customer_id = %s",
            (customer_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return {"customer_id": row[0], "display_name": row[1], "email": row[2]}


def verify():
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT current_user, current_database(), "
            "has_table_privilege(current_user, 'customers', 'SELECT'), "
            "has_table_privilege(current_user, 'customers', 'UPDATE')"
        )
        role, database, can_read, can_update = cur.fetchone()
    assert role == os.environ["DB_USER"], (role, os.environ["DB_USER"])
    assert database == os.environ["DB_NAME"], (database, os.environ["DB_NAME"])
    assert can_read is True, "app role must have SELECT on customers"
    assert can_update is False, "app role must not have UPDATE on customers"
    row = lookup(42)
    assert row == {
        "customer_id": 42,
        "display_name": "Demo Customer",
        "email": "demo@example.invalid",
    }, row
    return {
        "application_role": role,
        "database": database,
        "permissions": {"customers_select": can_read, "customers_update": can_update},
        "query": row,
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            result = {"status": "ok"}
            status = 200
        elif self.path == "/customer/42":
            result = lookup(42)
            status = 200 if result else 404
        else:
            result = {"error": "not found"}
            status = 404
        body = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        pass


if __name__ == "__main__":
    if len(os.sys.argv) > 1 and os.sys.argv[1] == "verify":
        print(json.dumps(verify(), sort_keys=True, indent=2))
    else:
        HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
