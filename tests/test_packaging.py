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
