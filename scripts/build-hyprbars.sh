#!/usr/bin/env bash
set -euo pipefail
macmode_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for command in git make pkg-config g++ python3 hyprctl; do
  command -v "$command" >/dev/null || { echo "Missing build prerequisite: $command" >&2; exit 1; }
done
macmode_build_tmp=$(mktemp -d)
trap 'rm -rf -- "$macmode_build_tmp"' EXIT
upstream=7644cecdb947060682891a0db2a0cdc5c0b9e704
git -c advice.detachedHead=false clone --quiet --depth 1 --branch v0.56.0 -- https://github.com/hyprwm/hyprland-plugins.git "$macmode_build_tmp/source"
[[ $(git -C "$macmode_build_tmp/source" rev-parse HEAD) == "$upstream" ]] || { echo 'Unexpected upstream source commit.' >&2; exit 1; }
python3 - <<'PY'
import json,pathlib,re,subprocess
version=json.loads(subprocess.check_output(['hyprctl','-j','version']))
include=pathlib.Path(subprocess.check_output(['pkg-config','--variable=includedir','hyprland'],text=True).strip())
choices=[include/'hyprland/src/version.h',include/'src/version.h']
header=next((p for p in choices if p.exists()),None)
if not header:raise SystemExit('Could not locate installed Hyprland version.h')
commit=re.search(r'#define GIT_COMMIT_HASH\s+"([^"]+)"',header.read_text()).group(1)
if commit!=version['commit']:raise SystemExit('Installed headers and running compositor do not match; refusing to build.')
PY
git -C "$macmode_build_tmp/source" apply "$macmode_root/vendor/hyprbars.patch"
make -C "$macmode_build_tmp/source/hyprbars" CXX="${CXX:-g++}"
python3 - "$macmode_root" "$macmode_build_tmp/source/hyprbars/hyprbars.so" <<'PY'
import hashlib,json,pathlib,platform,subprocess,sys
root,binary=map(pathlib.Path,sys.argv[1:])
version=json.loads(subprocess.check_output(['hyprctl','-j','version']))
blob=binary.read_bytes();temporary=root/'app/hyprbars.so.new';temporary.write_bytes(blob);temporary.replace(root/'app/hyprbars.so')
meta=json.loads((root/'vendor/hyprbars-build.json').read_text())
meta.update(hyprland_commit=version['commit'],hyprland_version=version['version'],architecture=platform.machine(),abi_hash=version['abiHash'],sha256=hashlib.sha256(blob).hexdigest())
(root/'vendor/hyprbars-build.json').write_text(json.dumps(meta,indent=2)+'\n')
(root/'app/hyprbars-build.lua').write_text('return { commit = '+json.dumps(version['commit'])+', version = '+json.dumps(version['version'])+', architecture = '+json.dumps(platform.machine())+' }\n')
print('Built extension for '+version['version']+'. Test it in an isolated compositor before deployment.')
PY
