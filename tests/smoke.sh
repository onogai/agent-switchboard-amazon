#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

state=$(mktemp -d)
state=$(realpath "$state")
project="amazoncheck$(python3 -c 'import uuid; print(uuid.uuid4().hex[:8])')"
standalone="${project}s"
network="${project}net"
standalone_network="${project}local"
export HOST_UID=$(id -u) HOST_GID=$(id -g)
test "$HOST_UID" -ne 0
test "$HOST_GID" -ne 0

cleanup() {
    local ids
    for name in "$project" "$standalone"; do
        ids=$(docker ps -aq --filter "label=com.docker.compose.project=$name" \
            --filter "label=com.switchboard.addon.state=$state/$name")
        if [[ -n "$ids" ]]; then
            docker rm -f -v $ids >&2
        fi
        docker image rm "$name-$name" >/dev/null 2>&1 || true
    done
    docker network rm "$network" "$standalone_network" >/dev/null 2>&1 || true
    rm -rf "$state"
}
trap cleanup EXIT

deploy() {
    SWITCHBOARD_ADDON_INSTANCE_NAME="$1" \
    SWITCHBOARD_ADDON_STATE_DIR="$state/$1" \
    SWITCHBOARD_NETWORK="$2" \
    "./$3"
}

check() {
    local container
    container=$(docker ps -q --filter "label=com.docker.compose.project=$1" \
        --filter "label=com.switchboard.addon.state=$state/$1")
    test -n "$container"
    docker inspect "$container" | python3 -c '
import json, os, sys
name, state, network, standalone = sys.argv[1:]
row, = json.load(sys.stdin)
assert row["State"]["Health"]["Status"] == "healthy"
assert row["Config"]["User"] == f"{os.getuid()}:{os.getgid()}"
assert row["Config"]["Labels"]["com.docker.compose.service"] == name
host = row["HostConfig"]
assert host["ReadonlyRootfs"] and not host["Privileged"] and host["CapDrop"] == ["ALL"]
assert "no-new-privileges:true" in host["SecurityOpt"]
mount, = [m for m in row["Mounts"] if m["Type"] != "tmpfs"]
assert mount["Type"] == "bind" and mount["Destination"] == "/data"
assert mount["Source"] == state + "/config" and not mount["RW"]
assert name in row["NetworkSettings"]["Networks"][network]["Aliases"]
ports = row["NetworkSettings"]["Ports"]
if standalone == "yes":
    assert ports["8769/tcp"] == [{"HostIp": "127.0.0.1", "HostPort": "8769"}]
else:
    assert not any(ports.values())
' "$1" "$state/$1" "$2" "$3"
    # A running container can retain an untagged image after a rebuild.
    # Run an independent HTTP client process inside it, not by its old image ID.
    docker exec -i "$container" python -c "$(cat tests/check_mcp.py)" \
        "http://$1:8769/mcp" --stdin-contracts < tests/contracts.json
}

docker network create "$network"
deploy "$project" "$network" install_addon.sh
check "$project" "$network" no
container=$(docker ps -q --filter "label=com.docker.compose.project=$project")
docker run --rm --pull never --network none \
    --mount "type=bind,src=$PWD/tests,dst=/tests,readonly" "$project-$project" \
    python -m unittest discover -s /tests -v

# Retain a harmless proxy setting without contacting it.
(umask 077; printf '%s\n' 'http://127.0.0.1:9' > "$state/$project/config/proxy-url")
docker stop "$container"
deploy "$project" "$network" install_addon.sh
test "$(cat "$state/$project/config/proxy-url")" = 'http://127.0.0.1:9'
check "$project" "$network" no

deploy "$standalone" "$standalone_network" install_standalone.sh
check "$standalone" "$standalone_network" yes
python3 -c "import socket; socket.create_connection(('127.0.0.1', 8769), timeout=5).close()"
echo "PASS native and standalone deployment, retained proxy configuration and MCP calls"
