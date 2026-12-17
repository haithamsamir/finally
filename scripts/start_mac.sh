#!/usr/bin/env bash
# Start the FinAlly container. Pass --build to force an image rebuild.
set -e
cd "$(dirname "$0")/.."
IMAGE=finally
NAME=finally

if [[ "$1" == "--build" ]] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  docker build -t "$IMAGE" .
fi
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -v finally-data:/app/db -p 127.0.0.1:8000:8000 --env-file .env "$IMAGE" >/dev/null
echo "FinAlly running at http://localhost:8000"
command -v open >/dev/null && open http://localhost:8000 || true
