# MacMode

## ⚡ One-line install

```sh
curl -fsSL https://raw.githubusercontent.com/RobbieUK1/MacMode/main/install.sh | bash
```

**A floating desktop with a glass app dock for Omarchy.**

MacMode adds a third layout to **Super+L**: tiling → scrolling → floating cards.
It works with the existing Lua-based desktop, without upgrading to Omarchy 4.5 RC.

![MacMode glass dock](docs/dock.png)

## Install with one line

Run as your normal desktop user, **without sudo**:

```bash
curl -fsSL https://raw.githubusercontent.com/RobbieUK1/MacMode/main/install.sh | bash
```

The installer downloads this repository, checks the prerequisites, backs up the
configuration it edits, registers the Omarchy plugin and starts the dock. No
system packages, boot settings or files under `/usr/share/omarchy` are changed.

**Tested:** Omarchy 4.0.6, Hyprland 0.56.2, Quickshell 0.3.2 on x86_64.
Requires Omarchy's Lua configuration, Python 3.11+, Git, curl, Hyprland and
Quickshell. Older `.conf`-based Omarchy installs are not supported. Other Lua
versions have not been validated.

The bundled button extension is tied to the tested compositor commit and ABI.
The installer checks the complete running ABI before permitting that binary.
A different build or architecture uses the native draggable-bar fallback,
which has no window-control buttons. The installer does not upgrade Hyprland.
See [compatibility](docs/COMPATIBILITY.md).

## What you get

- **Floating cards:** new windows initially use 75% of usable screen area,
  including their title bar, and cascade down/right so older cards remain visible.
- **56-pixel grab bars:** drag with the left mouse button, without Super.
- **Window controls:** larger minimize, maximize/restore and close buttons.
- **Edge resizing:** drag sides or corners; manual adjustments survive refreshes.
- **Theme-aware glass:** translucent dock, backdrop blur and colors from the active
  Omarchy palette; light and dark themes are supported.
- **App icons and pins:** search the drawer, drag apps onto the dock, reorder pins,
  and remove a pin through its right-click menu. Pins persist across logins.
- **Per-workspace behavior:** each monitor shows a dock for its active floating
  workspace. Layout selections reset on a new compositor session.

| Control | Action |
| --- | --- |
| **Super+L** | Tiling → scrolling → floating → tiling |
| **Super+Ctrl+Alt+F** | Toggle floating mode on the current workspace |
| **Super+M** | Minimize the focused floating card to the dock |
| Left-drag grab bar | Move the window |
| Drag side/corner | Resize the window |
| Click dock app | Launch, focus, restore, or cycle its windows |
| Middle-click dock app | Open another window |
| Right-click dock app | Pin/unpin and window actions |
| Right-click Apps icon | Restack at 75% or return to tiling |

**Super+L replaces the stock tiling/scrolling shortcut.** The other two shortcuts
are unassigned in the tested default configuration; check custom bindings before
installing. The installer keeps personal settings outside its marked blocks.

## Omarchy plugin integration

Plugin ID: `io.github.robbieuk1.macmode` (display name **MacMode**).

The manifest supplies an Omarchy service and an optional top-bar widget. The
installer enables the service in `shell.json`. Add the MacMode widget through
the normal bar editor if you want a clickable layout toggle. The dock runs in a
separate Quickshell process; it does not replace the Omarchy bar or launcher.

Use the installer even when installing from a clone: the plugin needs Hyprland
hooks as well as its manifest. The service keeps the dock available after shell
startup; use the CLI below for a full disable or uninstall.

## Commands

`~/.local/bin` must be on your PATH; otherwise invoke `~/.local/bin/macmode`.

```bash
macmode status       # Installation and recovery location
macmode cycle        # Same layout cycle as Super+L
macmode toggle       # Toggle the current floating workspace
macmode off          # Restore all managed workspaces/windows
macmode apps         # Open the app drawer while in floating mode
macmode restart      # Restart only the dock
macmode uninstall    # Restore windows and remove MacMode's configuration hooks
```

Run the same one-line installer to update. Pins and recovery backups are retained.
Installation/migration starts with layouts off; enable floating mode with Super+L.
The original local prototype is detected and its hooks are migrated to avoid
running two docks. Its old recovery command is bridged to the new uninstaller.

## Uninstall or recover without a desktop

Normal removal:

```bash
macmode uninstall
```

From a Linux recovery shell or TTY, with your root/home filesystems mounted:

```bash
bash /home/YOUR_USER/.config/omarchy/plugins/io.github.robbieuk1.macmode/uninstall.sh --offline
```

Use the path printed by the installer if your config directory is elsewhere.
The offline command does not contact Hyprland or require a graphical session.
Then reboot. It removes MacMode's startup/configuration hooks and plugin entry,
while retaining the payload, pins and backups for recovery.

**Read [RECOVERY.md](RECOVERY.md)** for manual recovery, button-extension disable,
backup locations and ownership details. A bootloader prompt is not a Linux shell;
use a TTY, recovery shell or a mounted/chrooted rescue environment.

## Build and development

```bash
git clone https://github.com/RobbieUK1/MacMode.git
cd MacMode
python3 -m unittest discover -s tests -v
bash install.sh
```

The included extension is built from the official hyprbars source with a small
patch that captures the clicked window address before spawning an action. It
was tested in an isolated nested compositor before live window tests. Source,
commit, license and build hash are in [THIRD_PARTY.md](THIRD_PARTY.md) and `vendor/`.
See [compatibility/build notes](docs/COMPATIBILITY.md) before rebuilding.

MacMode is MIT-licensed. Hyprbars remains BSD-3-Clause.
