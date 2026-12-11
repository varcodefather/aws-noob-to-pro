# Local security checks lab

Small Docker Compose demo for steps 1, 3, 4, 6, and 8 in episode run-of-show. Uses only synthetic data. Makes no AWS calls. PostgreSQL has no host-published port and shares an internal project network with app. App binds to `127.0.0.1:8088` only.

## Requirements

- Docker Engine with Compose plugin
- Internet access once to pull `postgres:17.12-alpine`, `python:3.13-alpine`, and build the small app image
- Free loopback port `8088`

## Start and inspect

Run commands from this directory:

```sh
docker compose up -d --build --wait
docker compose ps
docker compose port app 8080
curl --fail http://127.0.0.1:8088/health
curl --fail http://127.0.0.1:8088/customer/42
```

Expected customer response:

```json
{"customer_id": 42, "display_name": "Demo Customer", "email": "demo@example.invalid"}
```

The app connects as `lab_app`. Its database grants allow `SELECT` on `customers`; they do not grant writes or schema changes. App verification reads `current_user` and `current_database()` from PostgreSQL, then checks effective `SELECT` and `UPDATE` privileges:

```sh
docker compose exec -T db psql -U lab_admin -d security_lab -c "SELECT current_user, inet_server_addr();"
docker compose exec -T db psql -U lab_admin -d security_lab -c "SELECT grantee, privilege_type FROM information_schema.role_table_grants WHERE table_name = 'customers' ORDER BY grantee, privilege_type;"
docker compose exec -T app python app.py verify
```

There is no database host port. `docker compose port db 5432` should print no mapping. Only the app is published, explicitly on loopback.

## Real backup and clean restore

Work through the archive, clean target, restore, and app check in order. The fresh database command fails if the name already exists.

### Create and inspect the archive

```sh
mkdir -p backup && export DUMP=backup/customer-data.dump
docker compose exec -T db pg_dump -U lab_admin -d security_lab -Fc -t customers > "$DUMP"
test -s "$DUMP" && docker compose exec -T db pg_restore --list < "$DUMP"
```

Check for `TABLE public customers` and `TABLE DATA public customers` in the listing.

### Prove the target starts empty

```sh
docker compose exec -T db createdb -U lab_admin restore_check
docker compose exec -T db psql -AtU lab_admin -d restore_check -c '\dt'
```

Expect `Did not find any relations.`

### Restore under one transaction and apply reviewed grants

```sh
docker compose exec -T db pg_restore -U lab_admin -d restore_check --no-owner --no-acl -v -1 < "$DUMP"
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U lab_admin -d restore_check < restore-grants.sql
```

Check the restore exited successfully and created the table and primary key. Review `restore-grants.sql` before applying it.

### Run the application query against the restored database

```sh
docker compose exec -T -e DB_NAME=restore_check app python app.py verify
```

Check selected PostgreSQL patch after startup with `docker compose exec -T db psql -AtU lab_admin -d security_lab -c 'SHOW server_version;'`; expected `17.12`.

Restore target lives on same local PostgreSQL server as source. This proves backup readability and app query after restore; it does not prove isolation from a compromised server, host, or admin credential. Production recovery should restore into a separately controlled instance/account/network or isolated recovery environment and test access there.

Expected fields in the application check:

```json
{
  "application_role": "lab_app",
  "database": "restore_check",
  "permissions": {
    "customers_select": true,
    "customers_update": false
  },
  "query": {
    "customer_id": 42,
    "display_name": "Demo Customer",
    "email": "demo@example.invalid"
  }
}
```

Backup file lands at `backup/customer-data.dump`; `backup/` is git-ignored. For another recording run, remove the whole lab using teardown below, then start it fresh. This removes the named volume containing both databases.

## Stop and remove lab data

From this directory, remove this Compose project and its named volume:

```sh
docker compose down --volumes --remove-orphans
```

This removes synthetic database contents. To remove the synthetic backup too, run `rm -f backup/customer-data.dump` from this directory.
