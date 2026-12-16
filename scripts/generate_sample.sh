#!/usr/bin/env bash
set -euo pipefail
BASE_URL="${BASE_URL:-http://localhost:8000}"
AUTH=()
if [[ -n "${API_KEY:-}" ]]; then AUTH=(-H "X-API-Key: $API_KEY"); fi
JOB_JSON="$(curl --fail-with-body --silent --show-error -X POST "$BASE_URL/v1/videos/generate" \
  -H 'Content-Type: application/json' "${AUTH[@]}" \
  -d '{"prompt":"A quiet blue ocean at sunrise","kind":"text-to-video","language":"en","duration_seconds":3,"aspect_ratio":"16:9"}')"
JOB_ID="$(python -c 'import json,sys; print(json.load(sys.stdin)["job_id"])' <<<"$JOB_JSON")"
echo "Created job $JOB_ID"
for _ in $(seq 1 60); do
  STATE="$(curl --fail-with-body --silent --show-error "${AUTH[@]}" "$BASE_URL/v1/jobs/$JOB_ID")"
  STATUS="$(python -c 'import json,sys; print(json.load(sys.stdin)["status"])' <<<"$STATE")"
  echo "$STATE"
  if [[ "$STATUS" == "completed" ]]; then
    VIDEO_ID="$(python -c 'import json,sys; print(json.load(sys.stdin)["video_id"])' <<<"$STATE")"
    curl --fail-with-body --silent --show-error "${AUTH[@]}" \
      "$BASE_URL/v1/videos/$VIDEO_ID" -o "sample-$VIDEO_ID.mp4"
    echo "Saved sample-$VIDEO_ID.mp4"
    exit 0
  fi
  if [[ "$STATUS" == "failed" ]]; then exit 1; fi
  sleep 2
done
echo "Timed out waiting for job $JOB_ID" >&2
exit 1
