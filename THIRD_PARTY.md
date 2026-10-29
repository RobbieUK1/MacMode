# Third-party component: hyprbars

- Upstream: [hyprwm/hyprland-plugins](https://github.com/hyprwm/hyprland-plugins)
- Release: **v0.56.0**
- Source commit: `7644cecdb947060682891a0db2a0cdc5c0b9e704`
- Component: `hyprbars`
- License: **BSD-3-Clause**, retained in [vendor/hyprbars-LICENSE](vendor/hyprbars-LICENSE)
- Build provenance and binary SHA-256: [vendor/hyprbars-build.json](vendor/hyprbars-build.json)
- Local source patch: [vendor/hyprbars.patch](vendor/hyprbars.patch)

The patch replaces `{window_address}` inside button commands with the clicked
window's captured native address. This avoids relying on the active window when
an asynchronous command starts. No other upstream source is modified.

The included binary was built against the tested Hyprland 0.56.2 headers. It is
not a generic binary for arbitrary compositor versions. See
[compatibility notes](docs/COMPATIBILITY.md).
