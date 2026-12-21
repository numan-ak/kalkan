# The hosted demo of the gateway (D-023). Same code as the main image, without the dashboard build:
# the site serves its own in-browser panel. Started with GATEWAY_LIVE_DEMO=on, it makes its own
# signing keys, so no secret is copied to the host. railway.json sets the variables.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GATEWAY_HOST=0.0.0.0 GATEWAY_PORT=8080 \
    GATEWAY_AUDIT_DB=/data/audit.db GATEWAY_LIVE_DEMO=on
WORKDIR /app
COPY requirements.txt .
RUN grep -v '^pytest' requirements.txt > requirements-runtime.txt && pip install --no-cache-dir -r requirements-runtime.txt
COPY gateway/ gateway/
COPY connectors/ connectors/
COPY config/ config/
COPY anomaly/ anomaly/
RUN useradd --create-home --uid 1000 app && mkdir /data && chown app /data
USER app
EXPOSE 8080
CMD ["sh", "-c", "GATEWAY_PORT=${PORT:-8080} exec python -m gateway"]
