#!/usr/bin/env bash
set -euo pipefail
macmode_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 "$macmode_root/installer.py" uninstall "$@"
