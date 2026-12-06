# EMEET PIXY Control

Control the **EMEET PIXY** webcam (`328f:00c0`) from a native Linux desktop
app, and select the physical camera directly in your video applications.
The app uses Linux **V4L2** and the camera's HID interface for controls. It
does not require a virtual camera, `v4l2loopback`, kernel module signing, or
MOK enrollment.

> **Unofficial community project.** Not affiliated with or endorsed by EMEET.
> EMEET and PIXY are trademarks of their respective owner.

Developed on Fedora with KDE Plasma. Direct video, tracking and manual movement
have been tested on Fedora 45; earlier versions were also tested on Fedora 44
and CachyOS. Other setups are welcome to try it and report issues.

## Features

- Pan/tilt, centering and hardware zoom
- Face tracking, privacy, gesture, audio and anti-flicker controls
- Saved camera settings and a system-tray control menu
- Optional live preview with camera-supported resolution selection
- CLI and shortcut helper for privacy and tracking
- PIXY-specific udev rule for HID access

## Using the camera

1. Open the control panel. If the background app is already running,
   right-click its system-tray icon and select **Show Control Panel**.
2. The app starts in privacy mode and leaves the video stream released. Click
   **Privacy: On** to turn privacy off.
3. Select the physical **EMEET PIXY** in Meet, Teams, OBS, or another video
   application. Camera controls remain available while it uses the stream.
4. To use face tracking, click **Tracking ON** and test with video running and
   your face in view. Use **Tracking OFF** for manual pan and tilt.

The privacy label shows the current app-selected state, not the action.
Tracking selections made while privacy is on take effect when privacy is
turned off. A single click on the tray icon also toggles privacy.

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
- **Tracking does not respond:** turn privacy off, enable tracking, and test
  with a video stream running and your face in view. Tracking selected while
  privacy is on is applied when privacy is turned off.
- **Control panel does not open from the launcher:** if the background service
  is running, use the tray icon and choose **Show Control Panel**.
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
