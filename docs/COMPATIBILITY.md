# Compatibility

## Tested environment

- Omarchy **4.0.6** with its Lua Hyprland configuration
- Hyprland **0.56.2**, commit `efb50993780079460b0cbed1363e2166a2de1d9f`
- Quickshell **0.3.2**, Qt **6.12**
- Python **3.14** (minimum required: **3.11**, for `tomllib`)
- Arch Linux, x86_64, multiple monitors with fractional scaling

MacMode does not install Omarchy 4.5 RC or replace the compositor. Other versions
are not claimed as tested. Old `.conf` configurations are unsupported.

## Native buttons

Hyprland extensions are tied to their compositor build. MacMode checks the commit
and version before requesting its bundled extension; hyprbars also performs its
native ABI check. A build mismatch selects the previous Lua/native group-bar
fallback, providing 56px draggable strips without buttons.

The x86_64 binary is not loaded by installations on another architecture. The
installer creates `app/buttons-disabled` in that case. Delete that marker only
after supplying a compatible locally built binary and build metadata.

The bundled version is the official `hyprland-plugins` **v0.56.0**, source commit
`7644cecdb947060682891a0db2a0cdc5c0b9e704`, compiled against this machine's exact
0.56.2 headers. It carries one small patch for stable clicked-window targeting.
Its source and license are documented in [THIRD_PARTY.md](../THIRD_PARTY.md).

App rounding is zero for managed button-bar windows to avoid the reported
Hyprland 0.56 blur/rounding title-bar rendering issue. Normal windows outside
MacMode keep their original appearance. Fullscreen windows hide their bars.
Pre-existing native window groups are retained; they can show their group tabs
alongside the separate control bar.

## Rebuilding

Build tools/headers must already be installed. MacMode never adds packages or
updates your system automatically. The helper needs Git, patch, make, a C++23
compiler, pkg-config and the development headers required by hyprbars.

```bash
bash scripts/build-hyprbars.sh
```

It downloads the pinned upstream source into a temporary folder, applies the
published patch, builds against installed headers, and updates the binary and
metadata in this source checkout. It refuses to proceed when running compositor
and installed headers do not match. Pinned 0.56 source is not guaranteed to build
against later API releases; porting and testing may be needed.

Restart the compositor after deploying a newly built binary. Do not overwrite a
loaded `.so` in place; the MacMode installer replaces payload files atomically.

## Preserved behavior

Super+L is deliberately replaced. Super+Ctrl+Alt+F and Super+M are used as extra
controls; inspect personal shortcut overrides before installing. The installer
keeps a baseline for normal app blur, enabling blur for the dock while preserving
that baseline for application windows. Other shell layers may follow the global
blur setting if they already explicitly request it.

Pins persist; workspace modes are session-local. Native fullscreen, app-imposed
size constraints, and existing manual group behavior still apply. The cascade
wraps when it reaches the available screen edge. Dock edge selection/auto-hide
are not part of this release.
