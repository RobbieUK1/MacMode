import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


installer = module('macmode_installer', ROOT / 'installer.py')
controller = module('macmode_controller', ROOT / 'app/controller.py')


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='MacMode test ')
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "user's home with spaces"
        self.config = self.home / '.config'
        (self.config / 'hypr').mkdir(parents=True)
        (self.config / 'omarchy').mkdir()
        self.originals = {}
        for name in installer.FILES:
            value = '-- personal ' + name + '\n'
            path = self.config / 'hypr' / name
            path.write_text(value)
            self.originals[name] = value
        (self.config / 'hypr/hyprland.lua').write_text('require("hypr.bindings")\nrequire("hypr.looknfeel")\nrequire("hypr.autostart")\n')
        self.shell = {'version': 1, 'plugins': [{'id': 'other.service'}],
                      'bar': {'layout': {'right': [{'id': 'other.widget'}]}}}
        (self.config / 'omarchy/shell.json').write_text(json.dumps(self.shell))

    def install(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return installer.install(self.home, self.config, activate=False, checks=False)

    def remove(self, target):
        # The offline path must never invoke a compositor, network or shell command.
        with mock.patch.object(installer, 'run', side_effect=AssertionError('offline subprocess')), contextlib.redirect_stdout(io.StringIO()):
            installer.uninstall(target, offline=True)

    def test_install_update_and_repeated_offline_removal(self):
        target = self.install()
        pins = target / 'app/pins.json'
        pins.write_text('["custom.app"]')
        self.install()
        self.assertEqual(pins.read_text(), '["custom.app"]')
        for name in installer.FILES:
            text = (self.config / 'hypr' / name).read_text()
            self.assertEqual(text.count(installer.BEGIN), 1)
            self.assertIn(installer.PLUGIN_ID, text)
        entries = json.loads((self.config / 'omarchy/shell.json').read_text())['plugins']
        self.assertEqual(sum(e.get('id') == installer.PLUGIN_ID for e in entries), 1)
        self.remove(target)
        self.remove(target)
        for name, original in self.originals.items():
            self.assertEqual((self.config / 'hypr' / name).read_text(), original)
        self.assertEqual(json.loads((self.config / 'omarchy/shell.json').read_text()), self.shell)
        self.assertTrue(pins.exists())
        self.assertTrue((target / 'disabled').exists())
        self.assertFalse((self.home / '.local/bin/macmode').exists())

    def test_removal_preserves_later_personal_edits(self):
        target = self.install()
        path = self.config / 'hypr/bindings.lua'
        path.write_text(path.read_text() + '-- later personal edit\n')
        shell_path = self.config / 'omarchy/shell.json'
        shell = json.loads(shell_path.read_text())
        shell['idle'] = {'lock': 800}
        shell['bar']['layout']['right'].append({'id': installer.PLUGIN_ID})
        shell_path.write_text(json.dumps(shell))
        self.remove(target)
        self.assertEqual(path.read_text(), self.originals['bindings.lua'] + '-- later personal edit\n')
        result = json.loads(shell_path.read_text())
        self.assertEqual(result['idle']['lock'], 800)
        self.assertEqual(result['bar']['layout']['right'], [{'id': 'other.widget'}])

    def test_failed_update_restores_payload_and_config(self):
        target = self.install()
        payload = target / 'app/controller.py'
        payload.write_text(payload.read_text() + '\n# preserve this prior installed revision\n')
        (target / 'disabled').touch()
        before_payload = payload.read_bytes()
        before_state = (target / 'install-state.json').read_bytes()
        before = {name: (self.config / 'hypr' / name).read_bytes() for name in installer.FILES}
        with mock.patch.object(installer, 'json_edit', side_effect=RuntimeError('injected failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected failure'):
                self.install()
        self.assertEqual(payload.read_bytes(), before_payload)
        self.assertEqual((target / 'install-state.json').read_bytes(), before_state)
        self.assertTrue((target / 'disabled').exists())
        for name, value in before.items():
            self.assertEqual((self.config / 'hypr' / name).read_bytes(), value)

    def test_legacy_migration_and_original_recovery_path(self):
        for name in installer.FILES:
            path = self.config / 'hypr' / name
            path.write_text(path.read_text() + '\n' + installer.LEGACY[0] + '\n-- old prototype hook\n' + installer.LEGACY[1] + '\n')
        old = self.config / 'hypr/robbie-floating'
        old.mkdir()
        (old / 'rollback.sh').write_text('#!/bin/bash\nexit 0\n')
        (old / 'pins.json').write_text('["existing.pin"]')
        target = self.install()
        self.assertEqual((target / 'app/pins.json').read_text(), '["existing.pin"]')
        self.assertIn('MacMode migration', (old / 'rollback.sh').read_text())
        for name in installer.FILES:
            self.assertNotIn(installer.LEGACY[0], (self.config / 'hypr' / name).read_text())
        result = subprocess.run(['bash', str(old / 'rollback.sh'), '--offline'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for name, original in self.originals.items():
            self.assertEqual((self.config / 'hypr' / name).read_text(), original)

    def test_offline_uninstall_with_broken_shell_json_disables_startup(self):
        target = self.install()
        (self.config / 'omarchy/shell.json').write_text('{ broken')
        with contextlib.redirect_stderr(io.StringIO()):
            self.remove(target)
        for name in installer.FILES:
            self.assertNotIn(installer.BEGIN, (self.config / 'hypr' / name).read_text())
        self.assertTrue((target / 'disabled').exists())
        self.assertFalse((self.home / '.local/bin/macmode').exists())

    def test_other_architecture_disables_the_bundled_binary(self):
        with mock.patch.object(installer.platform, 'machine', return_value='aarch64'):
            target = self.install()
        self.assertTrue((target / 'app/buttons-disabled').exists())

    def test_reject_unrelated_cli_before_modifying_config(self):
        path = self.home / '.local/bin/macmode'
        path.parent.mkdir(parents=True)
        path.write_text('unrelated command')
        with self.assertRaisesRegex(RuntimeError, 'unrelated'):
            self.install()
        self.assertEqual(path.read_text(), 'unrelated command')
        for name, value in self.originals.items():
            self.assertEqual((self.config / 'hypr' / name).read_text(), value)

    def test_manifest_and_bundled_extension_integrity(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        self.assertEqual(manifest['name'], 'MacMode')
        self.assertEqual(manifest['id'], installer.PLUGIN_ID)
        for path in manifest['entryPoints'].values():
            self.assertTrue((ROOT / path).is_file())
        build = json.loads((ROOT / 'vendor/hyprbars-build.json').read_text())
        self.assertEqual(hashlib.sha256((ROOT / 'app/hyprbars.so').read_bytes()).hexdigest(), build['sha256'])
        self.assertTrue((ROOT / build['license']).exists())
        self.assertTrue((ROOT / build['patch']).exists())

    def test_card_area_and_scaled_monitor_bounds_include_titlebar(self):
        for monitor in ({'width': 3840, 'height': 2160, 'scale': 1.6, 'x': 2400, 'y': 0, 'reserved': [0, 35, 0, 88]},
                        {'width': 1920, 'height': 1200, 'scale': 1.6, 'x': 1800, 'y': 1350, 'reserved': [0, 35, 0, 0]}):
            available_w = monitor['width'] / monitor['scale']
            available_h = monitor['height'] / monitor['scale'] - 35 - 88
            positions = []
            for index in range(3):
                at, size = controller.card_geometry(monitor, index)
                self.assertAlmostEqual(size[0] * (size[1] + controller.TITLEBAR_HEIGHT) / (available_w * available_h), .75, delta=.003)
                self.assertGreaterEqual(at[1] - controller.TITLEBAR_HEIGHT, monitor['y'] + 35)
                self.assertLessEqual(at[1] + size[1], monitor['y'] + monitor['height'] / monitor['scale'] - 88)
                positions.append(tuple(at))
            self.assertEqual(len(set(positions)), 3)

    def test_pin_reorder_and_removal_are_persistent_without_duplicates(self):
        pins = self.home / 'pins.json'
        with mock.patch.object(controller, 'PINS', pins), contextlib.redirect_stdout(io.StringIO()):
            controller.edit_pins('pin', json.dumps({'id': 'example', 'before': 'foot'}))
            self.assertEqual(controller.read_pins()[0], 'example')
            controller.edit_pins('pin', json.dumps({'id': 'example', 'before': 'chromium'}))
            self.assertEqual(controller.read_pins().count('example'), 1)
            controller.edit_pins('unpin', json.dumps({'id': 'example'}))
            self.assertNotIn('example', controller.read_pins())

    def test_lua_and_shell_paths_with_spaces_and_apostrophes(self):
        executable = shutil.which('lua5.4') or shutil.which('lua')
        if not executable:
            self.skipTest('Lua not installed; static Lua syntax is checked separately when available')
        line = next(line for line in (ROOT / 'app/titlebars.lua').read_text().splitlines() if line.startswith('local function quote('))
        value = "user's home $literal `not-a-command`"
        code = line + '\nprint(quote(' + json.dumps(value) + '))\n'
        result = subprocess.check_output([executable, '-'], input=code, text=True).strip()
        self.assertEqual(shlex.split(result), [value])
        for file in (ROOT / 'app').glob('*.lua'):
            code = 'assert(loadfile(' + json.dumps(str(file)) + '))\n'
            subprocess.run([executable, '-'], input=code, text=True, check=True)

    def test_portable_native_loader_generates_three_safe_window_commands(self):
        executable = shutil.which('lua5.4') or shutil.which('lua')
        if not executable:
            self.skipTest('Lua interpreter not installed')
        app = self.home / 'native app'
        shutil.copytree(ROOT / 'app', app, ignore=shutil.ignore_patterns('__pycache__'))
        build = json.loads((ROOT / 'vendor/hyprbars-build.json').read_text())
        code = """hl = {
          version=function() return %s end,
          config=function() end, window_rule=function() end,
          on=function() end, get_windows=function() return {} end,
          plugin={load=function() end,hyprbars={add_button=function(b) print(b.action) end}},
        }
        dofile(%s)
        """ % (json.dumps(build['hyprland_version']), json.dumps(str(app / 'titlebars.lua')))
        env = dict(os.environ, HOME=str(self.home), HYPRLAND_INSTANCE_SIGNATURE=build['hyprland_commit']+'_test')
        commands = subprocess.check_output([executable, '-'], input=code, text=True, env=env).splitlines()
        self.assertEqual(len(commands), 3)
        for command, action in zip(commands, ('close', 'maximize', 'minimize')):
            self.assertEqual(shlex.split(command), ['python3', str(app / 'controller.py'), action, '{window_address}'])

    def test_no_machine_specific_paths_or_backups_in_payload(self):
        for folder in ('app', 'plugin', 'scripts', 'vendor'):
            for path in (ROOT / folder).rglob('*'):
                if not path.is_file() or '__pycache__' in path.parts:
                    continue
                blob = path.read_bytes()
                self.assertNotIn(b'/home/', blob, str(path))
                self.assertNotIn(b'Documents/Codex/', blob, str(path))
        self.assertFalse((ROOT / 'install-state.json').exists())
        self.assertFalse((ROOT / 'backups').exists())


if __name__ == '__main__':
    unittest.main()
