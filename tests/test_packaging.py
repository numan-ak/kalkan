"""Container packaging (NFR-10) must not leak secrets into images or containers (NFR-04)."""

from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_secrets_stay_out_of_the_image():
    ignored = (ROOT / ".dockerignore").read_text().splitlines()
    assert {".env", "keys/", ".git"} <= set(ignored)
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "COPY . " not in dockerfile and "keys" not in dockerfile.split("COPY", 1)[1]
    assert "USER app" in dockerfile  # not root


def test_compose_mounts_only_public_material():
    compose = (ROOT / "docker-compose.yml").read_text()
    assert "private.pem" not in compose.replace("the private key never", "")
    assert "./keys/public.pem:/run/keys/public.pem:ro" in compose
    assert "./keys/admin_token:/run/keys/admin_token:ro" in compose
    assert '"127.0.0.1:8080:8080"' in compose  # not published on every interface
    assert "GATEWAY_DETECTOR_URL: http://detector:8000" in compose


def test_runtime_requirements_include_the_http_client():
    runtime = (ROOT / "requirements.txt").read_text().split("# Tests")[0]
    assert "httpx2" in runtime  # screening and Salesforce need it in the container


def test_other_machines_reach_the_gateway_only_over_tls():
    """NFR-05, D-021: Caddy terminates HTTPS; the gateway's plain port is bound to loopback only."""
    compose = (ROOT / "docker-compose.yml").read_text()
    caddy = compose.split("  caddy:", 1)[1].split("\nvolumes:", 1)[0]
    assert "image: caddy:2" in caddy and "./deploy/Caddyfile:/etc/caddy/Caddyfile:ro" in caddy
    assert ":443\"" in caddy and "${KALKAN_BIND:-127.0.0.1}" in caddy  # local unless asked otherwise
    gateway = compose.split("  gateway:", 1)[1].split("  caddy:", 1)[0]
    ports = [line for line in gateway.splitlines() if ":8080" in line and '- "' in line]
    published = [line.split("#")[0].strip() for line in ports]
    assert published == ['- "127.0.0.1:8080:8080"']


def test_caddy_sends_hsts_and_streams_approvals():
    caddyfile = (ROOT / "deploy" / "Caddyfile").read_text()
    assert "tls {$KALKAN_TLS:internal}" in caddyfile
    assert 'Strict-Transport-Security "max-age=31536000"' in caddyfile
    assert "reverse_proxy gateway:8080" in caddyfile and "flush_interval -1" in caddyfile
    assert "admin off" in caddyfile  # no admin API inside the container
    assert "protocols h1 h2" in caddyfile  # no HTTP/3 advertised on a port that is not published


def test_dockerfile_instructions_carry_no_trailing_comments():
    """Docker reads `# ...` after an instruction as part of it: ENV then fails with "can't find =".

    Only whole-line comments are comments in a Dockerfile.
    """
    for number, line in enumerate((ROOT / "Dockerfile").read_text().splitlines(), 1):
        code = line.strip()
        if code and not code.startswith("#") and "#" in code:
            shell = code.startswith(("RUN", "CMD", "HEALTHCHECK")) or "'#" in code
            assert shell, f"Dockerfile:{number}: {line}"
