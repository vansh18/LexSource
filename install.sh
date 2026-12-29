#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$project_dir"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker was not found. Install Docker Desktop or Docker Engine with Compose, then try again." >&2
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "Docker Compose is unavailable. Update Docker Desktop or install the Compose plugin." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker is installed but not running. Start Docker Desktop or the Docker service, then try again." >&2
  exit 1
fi

env_file="$project_dir/.env"
touch "$env_file"
chmod 600 "$env_file" 2>/dev/null || true

random_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  else
    echo "OpenSSL is required to create local secrets." >&2
    exit 1
  fi
}

set_default() {
  local key="$1" value="$2" temporary="$env_file.tmp"
  local existing
  existing="$(awk -F= -v key="$key" '$1 == key { value=substr($0, index($0, "=")+1) } END { print value }' "$env_file")"
  if [[ -n "$existing" && "$existing" != *replace-with* && "$existing" != *change-me* && "$existing" != *local-development* ]]; then
    return
  fi
  if [[ "$value" == "__GENERATE_SECRET__" ]]; then
    value="$(random_secret)"
  fi
  awk -v key="$key" -v value="$value" '
    BEGIN { written=0 }
    index($0, key "=") == 1 { if (!written) print key "=" value; written=1; next }
    { print }
    END { if (!written) print key "=" value }
  ' "$env_file" > "$temporary"
  mv "$temporary" "$env_file"
  chmod 600 "$env_file" 2>/dev/null || true
}

set_default POSTGRES_PASSWORD __GENERATE_SECRET__
set_default AUTH_SECRET __GENERATE_SECRET__
set_default BACKEND_PORT 8010

read_env_value() {
  awk -F= -v key="$1" '$1 == key { value=substr($0, index($0, "=")+1) } END { print value }' "$env_file"
}
frontend_port="${FRONTEND_PORT:-$(read_env_value FRONTEND_PORT)}"
backend_port="${BACKEND_PORT:-$(read_env_value BACKEND_PORT)}"
postgres_port="${POSTGRES_PORT:-$(read_env_value POSTGRES_PORT)}"
frontend_port="${frontend_port:-3000}"
backend_port="${backend_port:-8010}"
postgres_port="${postgres_port:-5433}"

echo "Starting LexSource. The first run builds the containers and downloads the local embedding model."
docker compose up --build --detach --wait --wait-timeout 1800

echo
echo "LexSource is ready."
echo "Research workspace: http://localhost:$frontend_port"
echo "API documentation:  http://localhost:$backend_port/docs"
echo "Bundled corpus:      3 IT and data-protection PDFs indexed and embedded"
echo "PostgreSQL:          localhost:$postgres_port"
echo "Create your first account in the app; it becomes the administrator."
