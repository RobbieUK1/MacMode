#!/usr/bin/env python3
"""Reversible floating cards and dock state for the installed Hyprland."""
import fcntl
import json
import math
import os
import pathlib
import subprocess
import sys
import tomllib

BASE = pathlib.Path(__file__).resolve().parent
RUNTIME = pathlib.Path(os.environ.get('XDG_RUNTIME_DIR', '/run/user/' + str(os.getuid())))
SESSION = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', 'offline')
SESSION_KEY = ''.join(c for c in SESSION if c.isalnum() or c in '_-')
STATE = RUNTIME / ('macmode-' + SESSION_KEY + '.json')
LOCK = RUNTIME / ('macmode-' + SESSION_KEY + '.lock')
PINS = BASE / 'pins.json'
TITLEBAR_HEIGHT = 56


def atomic_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value))
    temporary.replace(path)


def save(state):
    atomic_json(STATE, state)


def ctl(*args, data=False):
    p = subprocess.run(['hyprctl', *args], capture_output=True, text=True, timeout=4)
    if p.returncode or (not data and p.stdout.strip() != 'ok'):
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return json.loads(p.stdout) if data else p.stdout


def dispatch(code):
    ctl('dispatch', code)


def window_arg(address):
    return json.dumps('address:' + address)


def floating(address, enabled):
    dispatch('hl.dsp.window.float({ window = %s, action = "%s" })' %
             (window_arg(address), 'on' if enabled else 'off'))


def move(address, workspace):
    dispatch('hl.dsp.window.move({ window = %s, workspace = %s, follow = false })' %
             (window_arg(address), json.dumps(str(workspace))))


def geometry(address, at, size):
    dispatch('hl.dsp.window.resize({ window = %s, x = %d, y = %d })' %
             (window_arg(address), size[0], size[1]))
    dispatch('hl.dsp.window.move({ window = %s, x = %d, y = %d })' %
             (window_arg(address), at[0], at[1]))


def card_geometry(monitor, index):
    """75% of usable area; both dimensions scaled by sqrt(.75)."""
    width, height = monitor['width'], monitor['height']
    if monitor.get('transform', 0) % 2:
        width, height = height, width
    width /= monitor['scale']
    height /= monitor['scale']
    left, top, right, bottom = monitor.get('reserved', [0, 0, 0, 0])
    available_w = max(100, width - left - right)
    available_h = max(100, height - top - max(bottom, 88))
    outer_height = round(available_h * math.sqrt(.75))
    size = [round(available_w * math.sqrt(.75)), max(80, outer_height - TITLEBAR_HEIGHT)]
    slack = min(available_w - size[0], available_h - outer_height)
    step = min(32, max(6, int((slack - 24) / 5)))
    slots = max(1, min(8, int(max(0, slack - 24) / step) + 1))
    offset = 12 + (index % slots) * step
    at = [round(monitor['x'] + left + offset), round(monitor['y'] + top + offset + TITLEBAR_HEIGHT)]
    return at, size


def restore(address, state):
    item = state['minimized'].get(address)
    if item:
        move(address, item['workspace'])
        del state['minimized'][address]


def original_record(client, previous=None):
    if isinstance(previous, dict):
        return previous
    return {'floating': client['floating'] if previous is None else previous,
            'at': client['at'], 'size': client['size'], 'stableId': client.get('stableId')}


def remove_titlebar(address, state):
    ctl('eval', 'if macmode_titlebars then macmode_titlebars.remove(%s) end' % json.dumps(address))
    state['titlebars'].pop(address, None)


def leave_workspace(target, state, clients):
    for address, record in list(state['titlebars'].items()):
        if record['workspace'] == target:
            remove_titlebar(address, state)
    restored = set()
    for address, item in list(state['minimized'].items()):
        if item['workspace'] == target:
            restore(address, state)
            restored.add(address)
    for client in clients:
        address = client['address']
        if (str(client['workspace']['id']) == target or address in restored) and not client.get('pinned'):
            record = state['workspaces'][target].get(address, False)
            was_floating = record.get('floating', False) if isinstance(record, dict) else record
            floating(address, was_floating)
            if was_floating and isinstance(record, dict):
                geometry(address, record['at'], record['size'])
        if address in state['workspaces'][target]:
            state['placed'].pop(address, None)
    del state['workspaces'][target]
    state['cascades'].pop(target, None)


def read_theme(path=None):
    path = path or pathlib.Path(os.environ.get('XDG_STATE_HOME', str(pathlib.Path.home() / '.local/state'))) / 'omarchy/current/theme/colors.toml'
    try:
        with path.open('rb') as stream:
            values = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError):
        values = {}
    defaults = {'background': '#101114', 'foreground': '#d6d8de', 'accent': '#b5bdc9',
                'muted': '#666c77', 'urgent': '#bb7c85', 'yellow': '#b9ab88', 'mode': 'dark'}
    for key in defaults:
        value = values.get('red' if key == 'urgent' else key)
        if isinstance(value, str):
            if key == 'mode' and value in ('light', 'dark'):
                defaults[key] = value
            elif value.startswith('#') and len(value) in (4, 7, 9):
                try:
                    int(value[1:], 16)
                    defaults[key] = value
                except ValueError:
                    pass
    if values.get('mode') not in ('light', 'dark'):
        color = defaults['background'].lstrip('#')
        if len(color) == 3:
            color = ''.join(channel * 2 for channel in color)
        if len(color) == 6:
            luminance = sum(int(color[i:i + 2], 16) * weight for i, weight in zip((0, 2, 4), (.2126, .7152, .0722))) / 255
            defaults['mode'] = 'light' if luminance > .6 else 'dark'
    return defaults


def read_pins():
    if PINS.exists():
        return json.loads(PINS.read_text())
    return ['foot', 'chromium', 'org.gnome.Nautilus']


def edit_pins(action, argument):
    payload = json.loads(argument)
    app_id = payload['id']
    if not isinstance(app_id, str) or not app_id or len(app_id) > 300 or any(c in app_id for c in '/\\\n\r\0'):
        raise ValueError('Invalid application id')
    pins = [p for p in read_pins() if p != app_id]
    if action == 'pin':
        before = payload.get('before', '')
        pins.insert(pins.index(before) if before in pins else len(pins), app_id)
    atomic_json(PINS, pins)
    print(json.dumps({'pins': pins}))


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else 'sync'
    argument = sys.argv[2] if len(sys.argv) > 2 else ''
    with open(LOCK, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action in ('pin', 'unpin'):
            edit_pins(action, argument)
            return
        state = json.loads(STATE.read_text()) if STATE.exists() else {'workspaces': {}, 'minimized': {}}
        state.setdefault('placed', {})
        state.setdefault('cascades', {})
        session = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
        if state.get('session', session) != session:
            state = {'workspaces': {}, 'minimized': {}, 'placed': {}, 'cascades': {}}
        state['session'] = session
        state.setdefault('titlebars', {})
        bar_height_changed = state.get('titlebar_height') != TITLEBAR_HEIGHT
        clients = ctl('-j', 'clients', data=True)
        monitors = ctl('-j', 'monitors', data=True)
        monitor_by_id = {m['id']: m for m in monitors}
        live = {c['address']: c for c in clients}
        for target, originals in state['workspaces'].items():
            state['workspaces'][target] = {a: record for a, record in originals.items() if a in live and
                (not isinstance(record, dict) or record.get('stableId') == live[a].get('stableId'))}
        state['minimized'] = {a: v for a, v in state['minimized'].items() if a in live}
        state['placed'] = {a: v for a, v in state['placed'].items() if a in live and v == live[a].get('stableId', live[a].get('pid'))}
        active = ctl('-j', 'activeworkspace', data=True)
        ws = str(active['id'])
        target = argument or ws
        leaving_cycle = action == 'cycle' and ws in state['workspaces']
        if action == 'cycle':
            if ws in state['workspaces'] or active.get('tiledLayout') == 'scrolling':
                action = 'toggle'
                target = ws
            else:
                ctl('eval', 'hl.workspace_rule({ workspace = %s, layout = "scrolling" })' % json.dumps(ws))
                action = 'sync'
        if action in ('toggle', 'reset'):
            for target in list(state['workspaces']) if action == 'reset' else [target]:
                if target in state['workspaces']:
                    leave_workspace(target, state, clients)
                elif action == 'toggle' and int(target) > 0:
                    state['workspaces'][target] = {}
                    state['cascades'][target] = 0
            if leaving_cycle and active.get('tiledLayout') != 'dwindle':
                ctl('eval', 'hl.workspace_rule({ workspace = %s, layout = "dwindle" })' % json.dumps(ws))
        elif action == 'arrange' and target in state['workspaces']:
            for client in clients:
                if str(client['workspace']['id']) == target:
                    state['placed'].pop(client['address'], None)
            state['cascades'][target] = 0
        elif action == 'minimize':
            client = live.get(argument, {}) if argument else ctl('-j', 'activewindow', data=True)
            client_ws = str(client.get('workspace', {}).get('id', 0))
            if client.get('address') and client_ws in state['workspaces'] and not client.get('pinned'):
                address = client['address']
                state['minimized'][address] = {'workspace': client_ws}
                save(state)
                move(address, 'special:macmode-minimized')
        elif action in ('focus', 'close', 'maximize') and argument in live:
            restore(argument, state)
            if action == 'focus':
                dispatch('hl.dsp.focus({ window = %s })' % window_arg(argument))
                dispatch('hl.dsp.window.alter_zorder({ window = %s, mode = "top" })' % window_arg(argument))
            elif action == 'maximize':
                dispatch('hl.dsp.window.fullscreen({ window = %s, mode = "maximized" })' % window_arg(argument))
            else:
                dispatch('hl.dsp.window.close({ window = %s })' % window_arg(argument))
        # Older/less recently focused windows go at the back of the cascade.
        for client in sorted(clients, key=lambda c: c.get('focusHistoryID', 0), reverse=True):
            target = str(client['workspace']['id'])
            address = client['address']
            if (target not in state['workspaces'] or client.get('pinned') or not client.get('mapped')
                    or client.get('hidden') or address in state['minimized']):
                continue
            originals = state['workspaces'][target]
            originals[address] = original_record(client, originals.get(address))
            if not client.get('fullscreen'):
                if not client['floating']:
                    save(state)
                    floating(address, True)
                if address not in state['placed']:
                    monitor = monitor_by_id.get(client['monitor'])
                    if monitor:
                        index = state['cascades'].get(target, 0)
                        at, size = card_geometry(monitor, index)
                        save(state)
                        geometry(address, at, size)
                        client['at'], client['size'] = at, size
                        dispatch('hl.dsp.window.alter_zorder({ window = %s, mode = "top" })' % window_arg(address))
                        state['placed'][address] = client.get('stableId', client.get('pid'))
                        state['cascades'][target] = index + 1
        for address, record in list(state['titlebars'].items()):
            if address not in live or record['stableId'] != live[address].get('stableId'):
                state['titlebars'].pop(address, None)
            elif str(live[address]['workspace']['id']) not in state['workspaces'] and address not in state['minimized']:
                remove_titlebar(address, state)
        for client in clients:
            target = str(client['workspace']['id'])
            address = client['address']
            if (target in state['workspaces'] and client.get('mapped') and not client.get('hidden')
                    and client.get('fullscreen') != 2 and address not in state['minimized']):
                if address not in state['titlebars'] or 'macmode-titlebar' not in client.get('tags', []) or bar_height_changed:
                    state['titlebars'][address] = {'stableId': client.get('stableId'), 'workspace': target}
                    save(state)
                    ctl('eval', 'if macmode_titlebars then macmode_titlebars.ensure(%s) end' % json.dumps(address))
                    # Existing cards may start against the top bar: leave room for their title strip.
                    monitor = monitor_by_id.get(client['monitor'])
                    if monitor and client['at'][1] < monitor['y'] + monitor.get('reserved', [0, 0, 0, 0])[1] + TITLEBAR_HEIGHT + 4:
                        dispatch('hl.dsp.window.move({ window = %s, x = %d, y = %d })' %
                                 (window_arg(address), client['at'][0], monitor['y'] + monitor.get('reserved', [0, 0, 0, 0])[1] + TITLEBAR_HEIGHT + 12))
                state['titlebars'][address]['workspace'] = target
        state['titlebar_height'] = TITLEBAR_HEIGHT
        theme_signature = json.dumps(read_theme(), sort_keys=True)
        if state.get('titlebar_theme') != theme_signature:
            ctl('eval', 'if macmode_titlebars then macmode_titlebars.apply_theme() end')
            state['titlebar_theme'] = theme_signature
        save(state)
        result = {'monitors': {}, 'pins': read_pins(), 'theme': read_theme(), 'focusedMonitor': next((m['name'] for m in monitors if m.get('focused')), '')}
        for monitor in monitors:
            target = str(monitor['activeWorkspace']['id'])
            windows = []
            for client in clients:
                address = client['address']
                minimized = address in state['minimized']
                origin = state['minimized'].get(address, {}).get('workspace')
                if (str(client['workspace']['id']) == target or origin == target) and client.get('mapped'):
                    windows.append({'address': address, 'title': client.get('title') or client.get('class') or 'Window',
                                    'app': client.get('class', ''), 'minimized': minimized,
                                    'focused': client.get('focusHistoryID') == 0})
            result['monitors'][monitor['name']] = {
                'enabled': target in state['workspaces'], 'workspace': target, 'windows': windows,
                'fullscreen': any(c.get('fullscreen') == 2 and str(c['workspace']['id']) == target for c in clients)}
        print(json.dumps(result))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
