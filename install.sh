#!/usr/bin/env bash
set -euo pipefail
for command in git python3; do
  command -v "$command" >/dev/null || { echo "MacMode requires $command." >&2; exit 1; }
done
# A local checkout installs directly. Piped installation downloads a clean checkout.
script_dir=""
if [[ -n ${BASH_SOURCE[0]:-} && -f ${BASH_SOURCE[0]} ]]; then
  script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
fi
if [[ -n $script_dir && -f $script_dir/manifest.json && -f $script_dir/installer.py ]]; then
  exec python3 "$script_dir/installer.py" install "$@"
fi
macmode_tmp=$(mktemp -d)
trap 'rm -rf -- "$macmode_tmp"' EXIT
ref=${MACMODE_REF:-main}
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$ref" -- https://github.com/RobbieUK1/MacMode.git "$macmode_tmp/source"
python3 "$macmode_tmp/source/installer.py" install "$@"
