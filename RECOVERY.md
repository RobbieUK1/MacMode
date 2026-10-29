# MacMode recovery

MacMode edits only user configuration and its own installation folder. It does
not change packages, kernel, bootloader, display manager or system-wide settings.

## Live removal

```bash
macmode uninstall
```

The command stops only the MacMode dock, restores minimized windows and original
floating/tiled states, removes its marked hooks and Omarchy service/widget
references, reloads Hyprland, and unloads its title-bar extension.

The installed payload, app pins and timestamped backups stay on disk. Uninstall
is idempotent. Personal edits outside MacMode's blocks are preserved.

## Offline removal

You can run this as your user or root from a Linux recovery shell/TTY. Mount or
unlock the installed root and home filesystems first. From rescue media, chroot
into the installed system before using its normal absolute paths.

```bash
bash /home/YOUR_USER/.config/omarchy/plugins/io.github.robbieuk1.macmode/uninstall.sh --offline
```

Use the exact path printed during installation, particularly with XDG overrides.
The uninstaller reads its saved installation metadata rather than relying on
root's `$HOME`. It does not contact Hyprland, Wayland, Quickshell or the network.
Reboot afterwards. Runtime workspace/minimized-window state is stored under the
user's runtime directory and does not survive a reboot.

A bootloader prompt cannot execute this command. Use a Linux shell or rescue
system; no graphical desktop is required.

## Manual fallback

If Python or the uninstaller cannot run:

1. Open `bindings.lua`, `looknfeel.lua` and `autostart.lua` in your Hyprland user
   config directory (normally `~/.config/hypr`).
2. Remove each complete block between `-- MACMODE BEGIN` and `-- MACMODE END`,
   including those marker lines. Leave unrelated content alone.
3. Remove `io.github.robbieuk1.macmode` from `plugins`, `disabledPlugins` and any
   bar layout in `~/.config/omarchy/shell.json`, preserving valid JSON.
4. Create an empty `disabled` file in the installed MacMode root folder. This
   prevents the service/start script from launching the dock if a reference was
   missed.
5. Reboot.

Those steps remove the title-bar loader as well, so the next desktop session
cannot load MacMode's compositor extension.

## Disable just the button extension

Create this marker in the installed plugin folder, then reboot:

```bash
touch /home/YOUR_USER/.config/omarchy/plugins/io.github.robbieuk1.macmode/app/buttons-disabled
```

MacMode uses the native 56px group-bar fallback instead of loading its binary
extension. That fallback provides draggable strips without buttons. Removing
the marker and rebooting permits the build-checked extension again.

## Backups

Each installation transaction creates a timestamped directory at:

```text
<installed-plugin>/backups/<UTC timestamp>/
```

It contains copies of configuration files before that transaction plus an index
of original locations. Backups may contain personal settings; they are created
on your machine and are never included in this repository.

The normal uninstaller removes only MacMode's own configuration, rather than
blindly replacing entire files with backups. If manually copying a backup,
remember that doing so also discards unrelated edits made after that backup.

If upgrading from the original local prototype, its `rollback.sh` path is kept
as a bridge to this uninstaller. Its previous script is included in the migration
backup. The migration disables the old hooks; uninstall does not reactivate them.

## What is tested

The original implementation passed live tests for layout cycling, card sizing,
minimize/restore, side/corner resizing, title-bar dragging and all window buttons.
The native extension was also tested in an isolated compositor, including reloads
and fallback behavior. Portable-package tests cover temporary-home installation,
updates, preservation of unrelated config, migration, failure rollback and
repeated offline uninstall. An actual recovery boot was not performed.
