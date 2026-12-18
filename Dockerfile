# MCP Agent Gateway (NFR-10). Built and started by docker compose together with the detector:
#
#   docker compose up --build        # gateway on http://127.0.0.1:8080/mcp
#
# Keys and secrets are never baked into the image (NFR-04): the compose file mounts the public key
# admin token and administrator accounts read-only and passes Salesforce settings from the git-ignored .env file.

FROM python:3.13-slim

# GATEWAY_AUDIT_DB: SQLite, used only when GATEWAY_DATABASE_URL is not set (compose sets it)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GATEWAY_HOST=0.0.0.0 \
    GATEWAY_PORT=8080 \
    GATEWAY_AUDIT_DB=/data/audit.db

WORKDIR /app

COPY requirements.txt .
RUN grep -v '^pytest' requirements.txt > requirements-runtime.txt \
    && pip install --no-cache-dir -r requirements-runtime.txt

COPY gateway/ gateway/
COPY connectors/ connectors/
COPY config/ config/
# the anomaly module (D-014): scoring code and the trained bundle; NumPy only at run time
COPY anomaly/ anomaly/
# the dashboard's built files (npm run build in dashboard/); served at /dashboard
COPY dashboard/dist/ dashboard/dist/

RUN useradd --create-home --uid 1000 app && mkdir /data && chown app /data
USER app

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4)"

CMD ["python", "-m", "gateway"]
