"""Amazon-owned configuration and native Compose deployment."""
import os
from pathlib import Path
import subprocess
import sys

from switchboard_shared import deployment as shared


def deploy(standalone: bool) -> None:
    root = Path(__file__).resolve().parent
    values = shared.read_environment(standalone_name="amazon" if standalone else None)
    state = Path(values["SWITCHBOARD_ADDON_STATE_DIR"])
    name, network = values["SWITCHBOARD_ADDON_INSTANCE_NAME"], values["SWITCHBOARD_NETWORK"]
    os.umask(0o077)
    owned = shared.check_namespace(shared.inspect_containers(), name, state, network)
    shared.ensure_network(network, standalone=standalone)

    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    shared.private_directory(state)
    config = state / "config"
    if not any(state.iterdir()):
        if owned:
            raise shared.DeploymentError("Retained configuration directory is missing")
        shared.private_directory(config, create=True)
    shared.private_directory(config)
    proxy = config / "proxy-url"
    if proxy.exists() or proxy.is_symlink():
        shared.private_file(proxy)

    rendered = shared.single_service_compose(
        (root / "compose.addon.yaml").read_text(), "amazon", name,
        standalone_port=8769 if standalone else None)
    shared.compose_up(root, rendered, values)


if __name__ == "__main__":
    try:
        if sys.argv[1:] not in ([], ["--standalone"]):
            raise shared.DeploymentError("Expected no arguments or --standalone")
        deploy(sys.argv[1:] == ["--standalone"])
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Amazon deployment failed: {exc}", file=sys.stderr)
        sys.exit(1)
