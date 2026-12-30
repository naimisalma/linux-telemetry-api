#!/usr/bin/env bash
set -euo pipefail

BASE_URL="http://127.0.0.1:8000"

echo "=== Vérification de santé ==="
curl -sS "$BASE_URL/health" | jq .

echo "=== Métriques système ==="
curl -sS "$BASE_URL/api/v1/system" | jq .

echo "=== Mise à jour du seuil (POST valide = 75 %) ==="
curl -sS -X POST "$BASE_URL/api/v1/config/threshold" \
  -H "Content-Type: application/json" \
  -d '{"max_memory_percent": 75}' | jq .

echo "=== État des alertes ==="
curl -sS "$BASE_URL/api/v1/alerts" | jq .

echo "=== Codes d'erreur attendus ==="
echo -n "Métrique inconnue (404 attendu) : "
curl -sS -o /dev/null -w "%{http_code}\n" "$BASE_URL/api/v1/metrics/invalid"

echo -n "Seuil hors plage (422 attendu) : "
curl -sS -o /dev/null -w "%{http_code}\n" -X POST "$BASE_URL/api/v1/config/threshold" \
  -H "Content-Type: application/json" \
  -d '{"max_memory_percent": 150}'
