# Install EMEET PIXY Control on Fedora

This guide covers the physical EMEET PIXY webcam on Fedora. The original app
was tested on Fedora 44; the direct-camera redesign and Fedora 45 need further
hardware validation.

## 1. Install prerequisites

```bash
sudo dnf install git python3 python3-pip v4l-utils
```

No RPM Fusion, `v4l2loopback`, akmods, kernel headers, or FFmpeg command is
required by this app. Fedora's normal USB webcam driver handles the physical
camera. Secure Boot can remain enabled; no MOK enrollment is needed for this
setup.

## 2. Install

```bash
git clone https://github.com/Mosh-85/emeet-pixy-control.git
cd emeet-pixy-control
./install.sh
```

Run the installer as your normal user, not with `sudo`. It requests elevated
privileges for the PIXY HID rule and any necessary group membership. If it adds
you to the `video` group, log out and back in. Reconnect the camera if HID
controls are denied.

If upgrading from an earlier version, the installer stops the old background
app and disables/removes this project's virtual-camera service. It leaves any
installed virtual-camera packages and enrolled keys untouched.

## 3. Use the camera

Check that the physical camera is detected:

```bash
v4l2-ctl --list-devices
```

Open **EMEET PIXY Control**, turn privacy off, and select **EMEET PIXY** in
your meeting or recording app. The control panel does not open the video stream
until you click **Start Preview**. Release preview before opening the camera
in another app.

If the app stops starting after a Fedora upgrade, update the repository and
rerun `./install.sh` to rebuild its Python environment.
