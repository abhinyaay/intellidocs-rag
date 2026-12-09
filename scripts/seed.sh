#!/usr/bin/env bash
# Upload the sample corpus into a running stack.
set -euo pipefail

API="${API:-http://localhost:8000}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SAMPLES="$HERE/samples"

if [ ! -d "$SAMPLES" ] || [ -z "$(ls -A "$SAMPLES" 2>/dev/null)" ]; then
  echo "No samples found. Generating them first..."
  python3 "$HERE/api/scripts/make_sample_docs.py" "$SAMPLES"
fi

echo "Waiting for the API..."
for _ in $(seq 1 60); do
  if curl -fsS "$API/health" >/dev/null 2>&1; then break; fi
  sleep 2
done

curl -fsS "$API/health" | python3 -m json.tool
echo

for file in "$SAMPLES"/*.pdf; do
  name="$(basename "$file")"
  printf '%-26s ' "$name"
  code=$(curl -sS -o /tmp/intellidocs-seed.json -w '%{http_code}' \
      -X POST "$API/documents" -F "file=@$file")
  if [ "$code" = "201" ]; then
    python3 - "$name" <<'PY'
import json, sys
with open("/tmp/intellidocs-seed.json") as fh:
    doc = json.load(fh)
print(f"indexed  {doc['page_count']} pages, {doc['chunk_count']} chunks, read via {doc['extraction']}")
PY
  elif [ "$code" = "409" ]; then
    echo "already indexed"
  else
    echo "FAILED (HTTP $code)"
    cat /tmp/intellidocs-seed.json
  fi
done

rm -f /tmp/intellidocs-seed.json
echo
echo "Seeded. Open http://localhost:5173"
