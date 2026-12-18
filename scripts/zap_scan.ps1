# OWASP ZAP scans of a running gateway (pentest/README.md, D-017). Windows PowerShell, Docker Desktop.
#
#   python -m gateway                  # in another terminal: the gateway on http://127.0.0.1:8080
#   .\scripts\zap_scan.ps1             # writes docs\results\pentest\zap-baseline.html and zap-api.html
#
# 1. Baseline scan of the dashboard (passive: headers, cookies, information leaks).
# 2. API scan of every admin endpoint in docs/analysis/openapi.json, logged in with the admin token
#    from keys/admin_token (the token is passed to ZAP only, never printed or saved in the report).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "docs\results\pentest"
$token = (Get-Content (Join-Path $root "keys\admin_token") -Raw).Trim()
$image = "ghcr.io/zaproxy/zaproxy:stable"
$target = "http://host.docker.internal:8080"

docker pull $image
docker run --rm -v "${out}:/zap/wrk:rw" -t $image zap-baseline.py `
    -t "$target/dashboard/" -r zap-baseline.html -J zap-baseline.json -I

Copy-Item (Join-Path $root "docs\analysis\openapi.json") (Join-Path $out "openapi.json")
docker run --rm -v "${out}:/zap/wrk:rw" -t $image zap-api-scan.py `
    -t /zap/wrk/openapi.json -f openapi -O $target -r zap-api.html -J zap-api.json -I `
    -z "-config replacer.full_list(0).description=auth -config replacer.full_list(0).enabled=true -config replacer.full_list(0).matchtype=REQ_HEADER -config replacer.full_list(0).matchstr=Authorization -config replacer.full_list(0).replacement=Bearer\ $token"
Remove-Item (Join-Path $out "openapi.json")
Remove-Item (Join-Path $out "zap.yaml") -ErrorAction SilentlyContinue  # ZAP's own working file
Write-Host "Reports: $out\zap-baseline.html, $out\zap-api.html"
