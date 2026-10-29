#!/usr/bin/env python3
"""Portable MacMode installation, surgical removal, and CLI."""
from __future__ import annotations
import argparse
import hashlib
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys

PLUGIN_ID = 'io.github.robbieuk1.macmode'
ROOT = Path(__file__).resolve().parent
BEGIN, END = '-- MACMODE BEGIN', '-- MACMODE END'
LEGACY = ('-- ROBBIE FLOATING BEGIN', '-- ROBBIE FLOATING END')
FILES = ('bindings.lua', 'looknfeel.lua', 'autostart.lua')


def lua(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def strip_block(text: str, begin: str = BEGIN, end: str = END) -> str:
    if (begin in text) != (end in text):
        raise ValueError('Incomplete managed configuration block; repair it before continuing.')
    return re.sub(r'\n?' + re.escape(begin) + r'\n.*?' + re.escape(end) + r'\n?', '', text, flags=re.S)


def atomic(path: Path, data: bytes, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.macmode-new')
    existing = path.stat() if path.exists() else None
    previous_mode = existing.st_mode & 0o777 if existing else None
    temporary.write_bytes(data)
    temporary.chmod(mode if mode is not None else (previous_mode or 0o600))
    if existing and os.geteuid() == 0:
        os.chown(temporary, existing.st_uid, existing.st_gid)
    temporary.replace(path)


def run(args: list[str], *, optional: bool = False, timeout: int = 15) -> str:
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        if optional:
            return ''
        raise
    if result.returncode and not optional:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Command failed: ' + args[0])
    return result.stdout


def stop_dock(root: Path) -> None:
    run(['quickshell', 'kill', '--path', str(root / 'app/shell.qml')], optional=True, timeout=5)


def launch(root: Path) -> None:
    command = 'bash ' + shlex.quote(str(root / 'scripts/start.sh'))
    output = run(['hyprctl', 'dispatch', 'hl.dsp.exec_cmd(' + lua(command) + ')'])
    if output.strip() != 'ok':
        raise RuntimeError(output.strip())


def preflight(home: Path, config: Path) -> None:
    if sys.version_info < (3, 11):
        raise RuntimeError('Python 3.11 or newer is required.')
    if os.geteuid() == 0:
        raise RuntimeError('Install MacMode as your desktop user, without sudo.')
    missing = [name for name in ('hyprctl', 'quickshell', 'bash', 'python3') if not shutil.which(name)]
    if missing:
        raise RuntimeError('Missing required commands: ' + ', '.join(missing))
    main = config / 'hypr/hyprland.lua'
    if not main.exists() or not all((config / 'hypr' / name).exists() for name in FILES):
        raise RuntimeError('MacMode requires Omarchy\'s Lua Hyprland configuration (bindings.lua, looknfeel.lua, autostart.lua).')
    if not (config / 'omarchy').is_dir():
        raise RuntimeError('No Omarchy user configuration was found.')


def blocks(target: Path, preserve_blur: bool) -> dict[str, str]:
    controller = 'python3 ' + shlex.quote(str(target / 'app/controller.py'))
    start = 'bash ' + shlex.quote(str(target / 'scripts/start.sh'))
    app_blur = '' if preserve_blur else '\nhl.window_rule({ name="macmode-app-blur", match={class=".*"}, no_blur=true })'
    body = {
        'bindings.lua': '\n'.join([
            '-- Super+L replaces the stock tiling/scrolling cycle while MacMode is installed.',
            'hl.unbind("SUPER + L")',
            'o.bind("SUPER + L", "MacMode: cycle tiling, scrolling, floating", ' + lua(controller + ' cycle') + ')',
            'o.bind("SUPER + CTRL + ALT + F", "MacMode: toggle floating workspace", ' + lua(controller + ' toggle') + ')',
            'o.bind("SUPER + M", "MacMode: minimize to dock", ' + lua(controller + ' minimize') + ')',
        ]),
        'looknfeel.lua': '''hl.config({
  general={resize_on_border=true,extend_border_grab_area=12,hover_icon_on_border=true},
  decoration={blur={enabled=true,size=6,passes=2}},
})''' + app_blur + '''
hl.layer_rule({name="macmode-glass",match={namespace="^macmode-dock$"},blur=true,blur_popups=true,ignore_alpha=0.05})
hl.window_rule({name="macmode-decoration",match={tag="macmode-titlebar"},decorate=true})
dofile(''' + lua(str(target / 'app/titlebars.lua')) + ')',
        'autostart.lua': 'o.launch_on_start(' + lua(start) + ')',
    }
    return {name: BEGIN + '\n' + text + '\n' + END + '\n' for name, text in body.items()}


def json_edit(path: Path, enabled: bool) -> None:
    data = json.loads(path.read_text()) if path.exists() else {'version': 1}
    plugins = data.setdefault('plugins', [])
    def is_us(entry):
        return entry == PLUGIN_ID or isinstance(entry, dict) and entry.get('id') == PLUGIN_ID
    data['plugins'] = [p for p in plugins if not is_us(p)]
    if enabled:
        data['plugins'].append({'id': PLUGIN_ID})
    else:
        if isinstance(data.get('disabledPlugins'), list):
            data['disabledPlugins'] = [p for p in data['disabledPlugins'] if p != PLUGIN_ID]
        for section in data.get('bar', {}).get('layout', {}).values():
            if isinstance(section, list):
                section[:] = [p for p in section if not is_us(p)]
    atomic(path, (json.dumps(data, indent=2) + '\n').encode())


def install(home: Path, config: Path, *, activate: bool = True, checks: bool = True) -> Path:
    home, config = home.resolve(), config.resolve()
    if checks:
        preflight(home, config)
    target = config / 'omarchy/plugins' / PLUGIN_ID
    shell = config / 'omarchy/shell.json'
    launcher = home / '.local/bin/macmode'
    if launcher.exists() and 'MacMode managed launcher' not in launcher.read_text():
        raise RuntimeError('An unrelated ~/.local/bin/macmode already exists; rename it first.')
    build_info = json.loads((ROOT / 'vendor/hyprbars-build.json').read_text())
    if hashlib.sha256((ROOT / 'app/hyprbars.so').read_bytes()).hexdigest() != build_info['sha256']:
        raise RuntimeError('Bundled title-bar extension checksum does not match its build metadata.')
    if shell.exists():
        json.loads(shell.read_text())  # Refuse malformed shell configuration before editing.
    state_path = target / 'install-state.json'
    previous = json.loads(state_path.read_text()) if state_path.exists() else {}
    legacy = any(LEGACY[0] in (config / 'hypr' / name).read_text() for name in FILES)
    if activate and checks:
        errors = run(['hyprctl', 'configerrors']).strip()
        if errors:
            raise RuntimeError('Fix existing Hyprland configuration errors before installing:\n' + errors)
    preserve_blur = previous.get('preserve_app_blur', False)
    if activate and not previous and not legacy:
        raw = run(['hyprctl', '-j', 'getoption', 'decoration:blur:enabled'], optional=True)
        if raw:
            preserve_blur = bool(json.loads(raw).get('bool', False))
    edited = [config / 'hypr' / name for name in FILES] + [shell, launcher]
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    backup = target / 'backups' / stamp
    backup.mkdir(parents=True)
    snapshots = {str(path): path.read_bytes() if path.exists() else None for path in edited}
    for index, (path, data) in enumerate(snapshots.items()):
        if data is not None:
            (backup / (str(index) + '-' + Path(path).name)).write_bytes(data)
    (backup / 'index.json').write_text(json.dumps({path: {'existed': data is not None} for path, data in snapshots.items()}, indent=2))
    state = {**previous, 'version': '0.1.0', 'home': str(home), 'config': str(config),
             'target': str(target), 'launcher': str(launcher), 'preserve_app_blur': preserve_blur,
             'shell_originally_existed': previous.get('shell_originally_existed', shell.exists()),
             'last_backup': str(backup), 'legacy_migrated': legacy or previous.get('legacy_migrated', False)}
    payload_snapshots = {}
    def put(path, data, mode=None):
        if path not in payload_snapshots:
            payload_snapshots[path] = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else (None, None)
        atomic(path, data, mode)
    try:
        # Backups/state and app pins are machine-local and are never replaced by payload copies.
        for name in ('app', 'plugin', 'scripts', 'vendor'):
            for source in (ROOT / name).rglob('*'):
                if source.is_file() and '__pycache__' not in source.parts:
                    dest = target / source.relative_to(ROOT)
                    put(dest, source.read_bytes(), source.stat().st_mode & 0o777)
        for name in ('manifest.json', 'installer.py', 'uninstall.sh', 'README.md', 'RECOVERY.md', 'LICENSE'):
            source = ROOT / name
            put(target / name, source.read_bytes(), source.stat().st_mode & 0o777)
        put(state_path, (json.dumps(state, indent=2) + '\n').encode())
        marker = target / 'disabled'
        if marker.exists():
            payload_snapshots[marker] = (marker.read_bytes(), marker.stat().st_mode & 0o777)
            marker.unlink()
        build = json.loads((target / 'vendor/hyprbars-build.json').read_text())
        binary_compatible = platform.machine() == build['architecture']
        if checks:
            raw_version = run(['hyprctl', '-j', 'version'], optional=True)
            try:
                current_version = json.loads(raw_version)
            except (ValueError, TypeError):
                current_version = {}
            binary_compatible = binary_compatible and current_version.get('abiHash') == build.get('abi_hash')
        if not binary_compatible:
            (target / 'app/buttons-disabled').touch()
        if legacy:
            old = config / 'hypr/robbie-floating'
            if activate:
                run(['quickshell', 'kill', '--path', str(old / 'shell.qml')], optional=True, timeout=5)
                run(['python3', str(old / 'controller.py'), 'reset'], optional=True)
                run(['hyprctl', 'plugin', 'unload', str(old / 'hyprbars.so')], optional=True)
            if (old / 'pins.json').exists() and not (target / 'app/pins.json').exists():
                atomic(target / 'app/pins.json', (old / 'pins.json').read_bytes())
        for name, block in blocks(target, preserve_blur).items():
            path = config / 'hypr' / name
            text = strip_block(path.read_text())
            if legacy:
                text = strip_block(text, *LEGACY)
            atomic(path, (text + '\n' + block).encode())
        json_edit(shell, True)
        content = '#!/bin/bash\n# MacMode managed launcher\nexec python3 ' + shlex.quote(str(target / 'installer.py')) + ' "$@"\n'
        atomic(launcher, content.encode(), 0o755)
        if activate:
            run(['hyprctl', 'reload'])
            errors = run(['hyprctl', 'configerrors']).strip()
            if errors:
                raise RuntimeError(errors)
            launch(target)
        if legacy and (config / 'hypr/robbie-floating/rollback.sh').exists():
            old_rollback = config / 'hypr/robbie-floating/rollback.sh'
            atomic(backup / 'legacy-rollback.sh', old_rollback.read_bytes(), 0o700)
            bridge = '#!/bin/bash\n# MacMode migration: preserve the original recovery command.\nexec bash ' + shlex.quote(str(target / 'uninstall.sh')) + ' "$@"\n'
            atomic(old_rollback, bridge.encode(), 0o755)
    except Exception:
        # Restore exactly the pre-transaction config; retained payload/backups aid diagnosis.
        if activate:
            stop_dock(target)
        for name, data in snapshots.items():
            path = Path(name)
            if data is None:
                path.unlink(missing_ok=True)
            else:
                atomic(path, data)
        for path, (data, mode) in reversed(list(payload_snapshots.items())):
            if data is None:
                path.unlink(missing_ok=True)
            else:
                atomic(path, data, mode)
        if activate:
            run(['hyprctl', 'reload'], optional=True)
            run(['hyprctl', 'plugin', 'unload', str(target / 'app/hyprbars.so')], optional=True)
            if legacy:
                command = 'bash ' + shlex.quote(str(config / 'hypr/robbie-floating/start.sh'))
                run(['hyprctl', 'dispatch', 'hl.dsp.exec_cmd(' + lua(command) + ')'], optional=True)
        raise
    print('MacMode installed: ' + str(target))
    print('Recovery: bash ' + shlex.quote(str(target / 'uninstall.sh')) + ' --offline')
    return target


def uninstall(root: Path = ROOT, *, offline: bool = False) -> None:
    state_file = root / 'install-state.json'
    if not state_file.exists():
        raise RuntimeError('No installation metadata found. Run this command from the installed MacMode folder.')
    state = json.loads(state_file.read_text())
    config = Path(state['config'])
    (root / 'disabled').touch()
    if not offline:
        stop_dock(root)
        run(['python3', str(root / 'app/controller.py'), 'reset'], optional=True)
    for name in FILES:
        path = config / 'hypr' / name
        if path.exists():
            text = strip_block(path.read_text())
            # In-place write preserves ownership when run as root from a recovery shell.
            path.write_text(text)
    shell = config / 'omarchy/shell.json'
    if shell.exists():
        try:
            json_edit(shell, False)
        except (ValueError, TypeError) as error:
            print('MacMode: shell.json could not be parsed; remove the plugin id manually. The disabled marker prevents startup. ' + str(error), file=sys.stderr)
            remaining = None
        else:
            remaining = json.loads(shell.read_text())
        if remaining is not None and not state['shell_originally_existed'] and not remaining.get('plugins') and set(remaining) <= {'version', 'plugins'}:
            shell.unlink()
    launcher = Path(state['launcher'])
    if launcher.exists() and 'MacMode managed launcher' in launcher.read_text():
        launcher.unlink()
    if not offline:
        run(['hyprctl', 'reload'], optional=True)
        run(['hyprctl', 'plugin', 'unload', str(root / 'app/hyprbars.so')], optional=True)
    print('MacMode disabled. Payload, app pins and recovery backups remain at ' + str(root))
    if offline:
        print('Reboot normally after recovery.')


def main() -> None:
    parser = argparse.ArgumentParser(description='MacMode installer and desktop controls')
    parser.add_argument('command', nargs='?', default='status', choices=('install', 'uninstall', 'status', 'toggle', 'cycle', 'off', 'restart', 'apps'))
    parser.add_argument('--offline', action='store_true', help='Uninstall without accessing the desktop session')
    parser.add_argument('--no-activate', action='store_true', help='Prepare installation without compositor reload/start commands')
    args = parser.parse_args()
    if args.command == 'install':
        install(Path.home(), Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))), activate=not args.no_activate)
    elif args.command == 'uninstall':
        uninstall(offline=args.offline)
    elif args.command in ('toggle', 'cycle', 'off'):
        result = run(['python3', str(ROOT / 'app/controller.py'), 'reset' if args.command == 'off' else args.command])
        if args.command == 'off':
            print('MacMode floating workspaces disabled.')
        else:
            print('MacMode workspace layout updated.')
    elif args.command == 'restart':
        stop_dock(ROOT)
        launch(ROOT)
    elif args.command == 'apps':
        run(['quickshell', 'ipc', '--path', str(ROOT / 'app/shell.qml'), 'call', 'macmode', 'openApps', ''])
    else:
        state = ROOT / 'install-state.json'
        print('MacMode ' + ('installed at ' + str(ROOT) if state.exists() else 'source checkout (run install.sh to install)'))
        if state.exists():
            print('Recovery: bash ' + shlex.quote(str(ROOT / 'uninstall.sh')) + ' --offline')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('MacMode: ' + str(error), file=sys.stderr)
        sys.exit(1)
