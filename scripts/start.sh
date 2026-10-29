#!/usr/bin/env bash
set -euo pipefail
macmode_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -f $macmode_root/install-state.json && ! -f $macmode_root/disabled ]] || exit 0
exec env QT_QUICK_BACKEND=software quickshell --path "$macmode_root/app/shell.qml" --no-duplicate --daemonize
