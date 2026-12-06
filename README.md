# EMEET PIXY Control

Control the **EMEET PIXY** webcam (`328f:00c0`) from a native Linux desktop app.
Select the physical PIXY directly in your video applications; no virtual
camera, `v4l2loopback`, kernel module signing, or MOK enrollment is required.

> **Unofficial community project.** Not affiliated with or endorsed by EMEET.
> EMEET and PIXY are trademarks of their respective owner.

Developed and tested with the EMEET PIXY on Fedora 44 with KDE Plasma. Also
tested on CachyOS; other distributions and desktop environments are welcome to
try it. The direct-camera redesign needs additional hardware testing.

## Features

- Pan/tilt, centering and hardware zoom
- Face tracking, privacy, gesture, audio and anti-flicker controls
- Saved camera settings and a system-tray control menu
- Optional live preview with camera-supported resolution selection
- CLI and shortcut helper for privacy and tracking
- PIXY-specific udev rule for HID access

## Using the camera

The app starts in privacy mode and leaves the video stream released, including
when launched in the background. Click **Privacy: On** in the control panel or
tray to turn privacy off, then select **EMEET PIXY** in Meet, Teams, OBS, or
another application.
The camera controls remain available while that application uses the stream.

For an in-app preview, first close or release the camera in the other
application, then click **Start Preview**. Click **Release Preview** before
using it elsewhere. Enabling privacy or closing the panel to the tray also
releases the preview. Most applications cannot use the same physical camera
stream simultaneously.

The preview resolution selector controls only the in-app preview; when the
stream is released, the conferencing application chooses its own video mode.
Native zoom may not work in some modes: on the tested PIXY it did not visibly
apply at 1920x1080 or higher, even when V4L2 accepted the value.

The PIXY's proprietary HID protocol does not provide a readable
tracking/privacy status. The GUI, tray and CLI share the last state set through
the app, but changes made using camera gestures do not update it.

## Requirements and installation

- Python 3.10+
- `v4l2-ctl` from `v4l-utils`
- systemd for desktop-session autostart
- PySide6 (installed in the app's private Python environment)

For Fedora, follow the [Fedora installation guide](emeet-pixy-control-fedora-guide.md).
For Arch/CachyOS, install `python`, `python-pip` and `v4l-utils`; for Debian
or Ubuntu, install `python3`, `python3-venv` and `v4l-utils`.

```bash
git clone https://github.com/Mosh-85/emeet-pixy-control.git
cd emeet-pixy-control
./install.sh
```

Run the installer as your normal user. It creates a private environment in
`~/.local/share/emeet-pixy-control`, installs the launcher and HID rule, and
enables a user service for `graphical-session.target`. It may add your user to
the `video` group; log out and back in if it does. Reconnect the camera if HID
access is denied immediately after installation.

When upgrading an older installation, the installer stops the old background
app and removes this project's legacy virtual-camera service and helper. It
does not uninstall FFmpeg or `v4l2loopback`, unload modules, or alter MOK keys.
On compositors that do not start `graphical-session.target`, start
`~/.local/share/emeet-pixy-control/venv/bin/emeet-pixy-control --background`
from the compositor's autostart instead.

## CLI

```bash
~/.local/share/emeet-pixy-control/venv/bin/emeet-pixy-cli status
~/.local/share/emeet-pixy-control/venv/bin/emeet-pixy-cli center
~/.local/share/emeet-pixy-control/venv/bin/emeet-pixy-cli privacy-toggle
~/.local/share/emeet-pixy-control/venv/bin/emeet-pixy-cli tracking-toggle
```

Privacy commands remember the previous camera position and tracking preference.
The installed `~/.local/bin/emeet-pixy-privacy-toggle` helper can be used in a
keyboard shortcut or status bar. Raw `track`, `idle` and `privacy` commands
switch modes directly without updating shared state.

## Troubleshooting

- **Camera unavailable in a video application:** turn privacy off, release the
  preview and close any other application using the camera. Select the physical
  PIXY, not an old virtual-camera entry.
- **HID permission denied:** check `/etc/udev/rules.d/70-emeet-pixy.rules`,
  then reconnect the PIXY.
- **App fails after a distribution upgrade:** update the repository and rerun
  `./install.sh`; it rebuilds the private environment when Python changes.
- **Preview fails while another app is using the camera:** close that app
  before starting preview.

## Uninstall

Run `./uninstall.sh`, or `./uninstall.sh --purge` to also remove saved settings.
System packages are left installed.

## Credits and license

The proprietary HID behavior was publicly reverse-engineered by Linux users;
this is an independently written implementation of those protocol facts.
See [CREDITS.md](CREDITS.md). Code is **GNU GPL v3 only**; see [LICENSE](LICENSE).
