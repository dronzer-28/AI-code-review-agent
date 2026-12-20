BODY='{"action":"opened","pull_request":{"number":1,"head":{"sha":"ea4bd71","ref":"fix/ssl-verify-cert"},"base":{"ref":"master"}},"repository":{"full_name":"dronzer-28/httpx"},"sender":{"login":"dronzer-28"}}' && \
SIG="sha256=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac 'local-e2e-secret' | awk '{print $NF}')" && \
curl -i -X POST http://localhost:8000/webhook/github \
  -H "X-GitHub-Event: pull_request" \
  -H "X-GitHub-Delivery: manual-$(date +%s)" \
  -H "X-Hub-Signature-256: $SIG" \
  -H "Content-Type: application/json" \
  -d "$BODY"