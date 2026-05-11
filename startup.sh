#!/bin/bash
set -e

PGDATA="/var/lib/postgresql/data"
PGUSER="invoice_user"
PGDB="invoice_db"
PGPASSWORD="invoice_password"

export PGPASSWORD

echo "=== Starting PostgreSQL ==="

if [ ! -d "$PGDATA" ] || [ -z "$(ls -A $PGDATA 2>/dev/null)" ]; then
    echo "=== Initializing PostgreSQL database ==="
    mkdir -p "$PGDATA"
    chown postgres:postgres "$PGDATA"
    su - postgres -c "/usr/lib/postgresql/15/bin/initdb -D $PGDATA --encoding=UTF8 --locale=C.UTF-8"

    echo "local all all trust" > "$PGDATA/pg_hba.conf"
    echo "host all all 127.0.0.1/32 trust" >> "$PGDATA/pg_hba.conf"
    echo "host all all ::1/128 trust" >> "$PGDATA/pg_hba.conf"
    echo "local replication all trust" >> "$PGDATA/pg_hba.conf"

    su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D $PGDATA -l /var/log/postgresql/postgresql.log start"
    sleep 2
    su - postgres -c "psql -c \"CREATE USER $PGUSER WITH PASSWORD '$PGPASSWORD' SUPERUSER;\""
    su - postgres -c "psql -c \"CREATE DATABASE $PGDB OWNER $PGUSER ENCODING 'UTF8' LC_COLLATE 'C.UTF-8' LC_CTYPE 'C.UTF-8' TEMPLATE template0;\""
    echo "=== PostgreSQL initialized ==="
else
    echo "=== Starting existing PostgreSQL ==="
    su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D $PGDATA -l /var/log/postgresql/postgresql.log start"
    sleep 2
fi

echo "=== Waiting for PostgreSQL to be ready ==="
until su - postgres -c "pg_isready" 2>/dev/null; do
    echo "  PostgreSQL not ready yet, waiting..."
    sleep 1
done
echo "=== PostgreSQL is ready ==="

echo "=== Running Django migrations ==="
cd /app
python manage.py migrate --noinput

echo "=== Seeding initial data ==="
python manage.py seed_data

echo "=== Collecting static files ==="
python manage.py collectstatic --noinput 2>/dev/null || true

echo "=== Starting Django server ==="
exec gunicorn --bind 0.0.0.0:8000 invoice_system.wsgi:application
