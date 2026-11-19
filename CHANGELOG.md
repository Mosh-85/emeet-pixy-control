# Changelog

## Unreleased - 2026-09-07

- Added background service startup and foreground preview-test modes to separate quiet autostart from visible testing
- Virtual Camera now starts automatically in foreground and background launches
- Privacy is applied before preview startup and re-applied after FFmpeg opens the camera
- Added tray-based controls, duplicate-instance protection, and clearer status handling for background operation
- Refined the UI with compact status/header layout, improved styling, wheel-safe settings controls, and clearer camera/tracking controls
- Improved keyboard/desktop privacy shortcuts and install setup for persistent virtual-camera and background app launch
- Added independent tracking and privacy controls with Waybar support
- Privacy mode now remembers and restores the latest pan, tilt, zoom, and tracking state
- Removed the obsolete Startup Defaults panel; camera controls now use the latest saved settings
- Improved virtual-camera ownership detection and restored the in-app preview after stopping the pipeline
- Made tracking/privacy indicators static because the proprietary HID protocol does not expose readable state
- Added installation support for user-level autostart and quick privacy toggles for Linux desktop environments
- Installer now rebuilds the app environment after a system Python upgrade (for example Fedora 44 → 45)
- Virtual-camera service now waits for Fedora's akmods, so it no longer fails on the first boot of a new kernel
- The background app now starts and stops with the graphical session and no longer needs lingering enabled
- Uninstaller now also removes the background user service, the privacy-toggle helper and (with `--purge`) the saved privacy/tracking state
- The GUI calls the backend in-process instead of starting a Python subprocess per action, making PTZ and status updates noticeably faster
- Privacy and tracking state is now shared between the app, the tray, the CLI and `emeet-pixy-privacy-toggle`; added `privacy-on|off|toggle` and `tracking-on|off|toggle` CLI commands
- Device discovery and status parsing now live in one place; virtual-camera lock moved to `$XDG_RUNTIME_DIR`
- Package version now comes from `emeet_pixy_control.__version__`, and project URLs point to this repository

## 0.1.0 - 2026-08-24

Initial public preview.

- Native PySide6 preview/control GUI
- Dynamic PIXY video/HID discovery
- PTZ, center, zoom, tracking, privacy, gesture, audio and anti-flicker controls
- Resolution selection and saved settings
- Release Preview mode for direct use by Meet/OBS/Teams
- FFmpeg + v4l2loopback Virtual Camera mode
- Persistent virtual-camera systemd service
- Targeted udev permissions for EMEET PIXY HID access
- Responsive split layout with scrollable controls
- Desktop launcher and project icon
