#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

state=$(mktemp -d)
project="amazon-check-${state##*.}"
project=$(printf '%s' "$project" | tr '[:upper:]' '[:lower:]')
export SWITCHBOARD_ADDON_STATE="$state"
export SWITCHBOARD_ADDONS_NETWORK="$project"
export SWITCHBOARD_ADDON_DNS=addon-amazon-check
export HOST_UID=65532 HOST_GID=65532
compose=(docker compose --project-name "$project" -f compose.addon.yaml)

cleanup() {
    "${compose[@]}" down --remove-orphans --rmi local >&2 || true
    docker network rm "$SWITCHBOARD_ADDONS_NETWORK" >/dev/null 2>&1 || true
    rmdir "$state/config" "$state"
}
trap cleanup EXIT
mkdir "$state/config"

docker network create "$SWITCHBOARD_ADDONS_NETWORK"
"${compose[@]}" config --quiet
"${compose[@]}" up --build --wait --wait-timeout 45
container=$("${compose[@]}" ps -q amazonmcp)
test -z "$(docker port "$container")"
image=$(docker inspect --format '{{.Image}}' "$container")
docker run --rm --network "$SWITCHBOARD_ADDONS_NETWORK" \
    --mount "type=bind,src=$PWD/tests,dst=/tests,readonly" "$image" \
    python /tests/check_mcp.py "http://$SWITCHBOARD_ADDON_DNS:8769/mcp"
docker run --rm --network none \
    --mount "type=bind,src=$PWD/tests,dst=/tests,readonly" "$image" \
    python -m unittest discover -s /tests -v
