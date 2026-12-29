#!/bin/sh
set -e

DB_DIR="$(dirname "${SQLITE_PATH:-/app/data/db.sqlite3}")"
mkdir -p "$DB_DIR" "${MEDIA_ROOT:-/app/media}"

echo "==> [1/3] Chạy migrate CSDL..."
python manage.py migrate --noinput

if [ "${AUTO_SEED_DATA:-true}" = "true" ]; then
    echo "==> [2/3] Kiểm tra và nạp dữ liệu mẫu Cần Thơ (nếu CSDL trống)..."
    python manage.py seed_data
fi

echo "==> [3/3] Khởi động Gunicorn trên cổng ${PORT:-8000}..."
exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
