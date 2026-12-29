FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/appuser \
    PORT=8000 \
    SQLITE_PATH=/app/data/db.sqlite3 \
    MEDIA_ROOT=/app/media

WORKDIR /app

# Cài đặt font tiếng Việt DejaVuSans cho ReportLab xuất PDF hợp đồng/biên nhận có dấu
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . /app/

# Chuẩn hóa LF cho script khởi động, gom static files và phân quyền user non-root
RUN sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh \
    && mkdir -p /app/data /app/media /app/staticfiles \
    && SECRET_KEY=docker-build-collectstatic DEBUG=False python manage.py collectstatic --noinput \
    && useradd -m -u 1000 appuser \
    && chown -R appuser:appuser /app /home/appuser \
    && chmod -R 775 /app/data /app/media /app/staticfiles

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
