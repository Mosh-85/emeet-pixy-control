#!/usr/bin/env python3
"""Low-level EMEET PIXY controls for Linux.

This is an independently written implementation of publicly documented and
community-reverse-engineered UVC/HID protocol facts for the EMEET PIXY
(USB 328f:00c0). See CREDITS.md for provenance.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable, Iterator

logger = logging.getLogger(__name__)

VENDOR_ID = "328F"
PRODUCT_ID = "00C0"
HID_ID = f"0003:0000{VENDOR_ID}:000000{PRODUCT_ID}"

PAN_MIN = -540000
PAN_MAX = 540000
TILT_MIN = -324000
TILT_MAX = 324000
ZOOM_MIN = 100
ZOOM_MAX = 150
DEGREE_UNIT = 3600
STEP_DEG = 2
STEP = STEP_DEG * DEGREE_UNIT

V4L2_CTL = shutil.which("v4l2-ctl") or "/usr/bin/v4l2-ctl"
VIRTUAL_CAMERA_NAME = "EMEET PIXY Virtual Camera"

AXES = ("pan", "tilt", "zoom")
PRIVACY_STATE = "privacy-state"
TRACKING_STATE = "tracking-state"

VIDEO_COMMANDS = (
    "left", "right", "up", "down", "zoom-in", "zoom-out",
    "center", "pan", "tilt", "zoom", "status", "flicker",
)
HID_COMMANDS = (
    "idle", "track", "privacy", "gesture-on", "gesture-off",
    "audio", "auto-privacy",
)
PRIVACY_COMMANDS = ("privacy-on", "privacy-off", "privacy-toggle")
TRACKING_COMMANDS = ("tracking-on", "tracking-off", "tracking-toggle")
COMMANDS = VIDEO_COMMANDS + HID_COMMANDS + PRIVACY_COMMANDS + TRACKING_COMMANDS


class PixyError(RuntimeError):
    """Raised when the PIXY cannot be controlled."""


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(value, maximum))


def _video_candidates() -> Iterable[Path]:
    root = Path("/sys/class/video4linux")
    if not root.exists():
        return []
    return sorted(
        root.glob("video*"),
        key=lambda p: int(p.name.removeprefix("video"))
        if p.name.removeprefix("video").isdigit()
        else 9999,
    )


def _named_video_nodes() -> Iterator[tuple[str, str]]:
    for dev_dir in _video_candidates():
        try:
            name = (dev_dir / "name").read_text().strip()
        except OSError:
            continue
        yield f"/dev/{dev_dir.name}", name


def _physical_video_nodes() -> Iterator[str]:
    for device, name in _named_video_nodes():
        name = name.upper()
        if "EMEET" in name and "PIXY" in name and "VIRTUAL" not in name:
            yield device


def _v4l2_query(device: str, *args: str, timeout: float = 5) -> str:
    try:
        result = subprocess.run(
            [V4L2_CTL, "-d", device, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout


def find_video_device() -> str | None:
    """Return the physical PIXY video node that exposes PTZ controls."""
    for device in _physical_video_nodes():
        controls = _v4l2_query(device, "-l")
        if "pan_absolute" in controls and "tilt_absolute" in controls:
            return device
    logger.debug("No PIXY video node with PTZ controls found")
    return None


def find_capture_device() -> str | None:
    """Return the physical PIXY video node that streams MJPEG."""
    for device in _physical_video_nodes():
        if "MJPG" in _v4l2_query(device, "--list-formats-ext", timeout=2):
            return device
    return None


def find_virtual_device() -> str | None:
    """Return the v4l2loopback node created for the PIXY virtual camera."""
    for device, name in _named_video_nodes():
        if name == VIRTUAL_CAMERA_NAME:
            return device
    return None


def find_hidraw_device() -> str | None:
    """Return the PIXY HID node by exact USB HID identity."""
    root = Path("/sys/class/hidraw")
    if not root.exists():
        return None
    for dev_dir in sorted(root.glob("hidraw*")):
        uevent = dev_dir / "device/uevent"
        try:
            text = uevent.read_text().upper()
        except OSError:
            continue
        if HID_ID in text or (
            "HID_NAME=EMEET EMEET PIXY" in text
            and VENDOR_ID in text
            and PRODUCT_ID in text
        ):
            return f"/dev/{dev_dir.name}"
    return None


def get_control(device: str, control: str) -> int:
    """Get the value of a V4L2 control."""
    try:
        result = subprocess.run(
            [V4L2_CTL, "-d", device, f"--get-ctrl={control}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PixyError(f"Failed to get control {control}: {exc}")

    if result.returncode != 0:
        raise PixyError(result.stderr.strip() or f"Unable to read {control}")
    if ":" not in result.stdout:
        raise PixyError(f"Unexpected v4l2-ctl output for {control}")
    return int(result.stdout.split(":", 1)[1].strip())


def set_control(device: str, control: str, value: int) -> None:
    """Set the value of a V4L2 control."""
    try:
        result = subprocess.run(
            [V4L2_CTL, "-d", device, f"--set-ctrl={control}={value}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PixyError(f"Failed to set control {control}: {exc}")

    if result.returncode != 0:
        raise PixyError(result.stderr.strip() or f"Unable to set {control}")


def build_hid_report(payload: Iterable[int]) -> bytes:
    data = bytes(payload)
    if len(data) > 32:
        raise PixyError("HID report is longer than 32 bytes")
    return data + bytes(32 - len(data))


def send_hid_report(device: str, payload: Iterable[int]) -> None:
    report = build_hid_report(payload)
    try:
        with open(device, "wb", buffering=0) as hid:
            hid.write(report)
    except PermissionError as exc:
        raise PixyError(
            f"Permission denied writing to {device}. Install the supplied udev rule."
        ) from exc
    except OSError as exc:
        raise PixyError(f"Unable to write to {device}: {exc}") from exc


def set_tracking(device: str, mode: int) -> None:
    if mode not in (0x00, 0x01, 0x02):
        raise PixyError("Invalid tracking mode")
    send_hid_report(device, [0x09, 0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0x01, mode])
    time.sleep(0.2)
    send_hid_report(device, [0x09, 0x01, 0x01, 0x01])


def set_gesture(device: str, enabled: bool) -> None:
    value = 0x01 if enabled else 0x00
    send_hid_report(
        device,
        [0x09, 0x04, 0x02, 0x00, 0x00, 0x02, 0x00, 0x02, 0x02, value],
    )
    time.sleep(0.2)
    send_hid_report(device, [0x09, 0x04, 0x02, 0x01, 0x00, 0x01, 0x00, 0x01, 0x02])


def set_audio_mode(device: str, mode: int) -> None:
    if mode not in (0x01, 0x02, 0x03):
        raise PixyError("Invalid audio mode")
    send_hid_report(device, [0x09, 0x05, 0x00, 0x03, 0x00, 0x01, 0x00, 0x01, mode])
    time.sleep(0.2)
    send_hid_report(device, [0x09, 0x05, 0x00, 0x04])


def set_auto_privacy(device: str, seconds: int) -> None:
    seconds = clamp(seconds, 0, 255)
    send_hid_report(
        device,
        [0x09, 0x02, 0x01, 0x00, 0x00, 0x04, 0x00, 0x04, seconds],
    )
    time.sleep(0.2)
    send_hid_report(device, [0x09, 0x02, 0x01, 0x01])


def read_position(video_device: str) -> dict[str, int]:
    """Return pan/tilt in degrees and zoom in native units."""
    return {
        "pan": get_control(video_device, "pan_absolute") // DEGREE_UNIT,
        "tilt": get_control(video_device, "tilt_absolute") // DEGREE_UNIT,
        "zoom": get_control(video_device, "zoom_absolute"),
    }


def apply_position(video_device: str, position: dict[str, int]) -> None:
    """Move to pan/tilt degrees and zoom units; missing axes are left as-is."""
    if "pan" in position:
        set_control(
            video_device,
            "pan_absolute",
            clamp(position["pan"] * DEGREE_UNIT, PAN_MIN, PAN_MAX),
        )
    if "tilt" in position:
        set_control(
            video_device,
            "tilt_absolute",
            clamp(position["tilt"] * DEGREE_UNIT, TILT_MIN, TILT_MAX),
        )
    if "zoom" in position:
        set_control(
            video_device,
            "zoom_absolute",
            clamp(position["zoom"], ZOOM_MIN, ZOOM_MAX),
        )


def status_text(video_device: str) -> str:
    position = read_position(video_device)
    return (
        f"Device: {video_device}\n"
        f"pan:  {position['pan']} deg\n"
        f"tilt: {position['tilt']} deg\n"
        f"zoom: {position['zoom']}"
    )


def parse_status(text: str) -> dict[str, int]:
    """Parse the pan/tilt/zoom values printed by status_text()."""
    position = {}
    for line in text.splitlines():
        key, separator, rest = line.partition(":")
        key = key.strip()
        if not separator or key not in AXES:
            continue
        try:
            position[key] = int(rest.split()[0])
        except (IndexError, ValueError):
            continue
    return position


# Privacy/tracking state is shared by the GUI, the CLI and the privacy-toggle
# helper so that toggling from any of them keeps the others in sync.

def state_dir() -> Path:
    state_home = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(state_home) / "emeet-pixy-control"


def read_flag(name: str) -> bool:
    try:
        return (state_dir() / name).read_text().strip() == "on"
    except OSError:
        return False


def write_flag(name: str, enabled: bool) -> None:
    path = state_dir() / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("on\n" if enabled else "off\n")


def privacy_enabled() -> bool:
    return read_flag(PRIVACY_STATE)


def tracking_enabled() -> bool:
    return read_flag(TRACKING_STATE)


def save_privacy_position(position: dict[str, int]) -> None:
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    for axis in AXES:
        if axis in position:
            (directory / f"privacy-{axis}").write_text(f"{position[axis]}\n")


def load_privacy_position() -> dict[str, int]:
    position = {}
    for axis in AXES:
        try:
            position[axis] = int(
                (state_dir() / f"privacy-{axis}").read_text().strip()
            )
        except (OSError, ValueError):
            continue
    return position


def enable_privacy(hid_device: str, video_device: str | None) -> str:
    """Enter privacy mode, remembering where the camera was pointing."""
    if not privacy_enabled():
        try:
            if video_device is None:
                raise PixyError("video device not found")
            save_privacy_position(read_position(video_device))
        except PixyError as exc:
            logger.warning("Could not save the camera position: %s", exc)
    set_tracking(hid_device, 0x02)
    write_flag(PRIVACY_STATE, True)
    return "Privacy mode ON"


def disable_privacy(hid_device: str, video_device: str | None) -> str:
    """Leave privacy mode and return to the saved position and tracking mode."""
    set_tracking(hid_device, 0x01 if tracking_enabled() else 0x00)
    position = load_privacy_position()
    if position:
        try:
            if video_device is None:
                raise PixyError("video device not found")
            apply_position(video_device, position)
        except PixyError as exc:
            logger.warning("Could not restore the camera position: %s", exc)
    write_flag(PRIVACY_STATE, False)
    return "Privacy mode OFF"


def set_tracking_preference(hid_device: str, enabled: bool) -> str:
    """Store the tracking preference; apply it now unless privacy is active."""
    label = "Tracking ON" if enabled else "Tracking OFF"
    if privacy_enabled():
        write_flag(TRACKING_STATE, enabled)
        return f"{label} (applies when privacy mode is turned off)"
    set_tracking(hid_device, 0x01 if enabled else 0x00)
    write_flag(TRACKING_STATE, enabled)
    return label


def execute(command: str, value: str | None = None) -> str:
    if not isinstance(command, str):
        raise TypeError("Command must be a string")
    if value is not None and not isinstance(value, str):
        raise TypeError("Value must be a string or None")

    hid_commands = HID_COMMANDS + PRIVACY_COMMANDS + TRACKING_COMMANDS
    # Privacy commands save/restore the position when the video node exists.
    wants_video = command in VIDEO_COMMANDS or command in PRIVACY_COMMANDS

    video = find_video_device() if wants_video else None
    hid = find_hidraw_device() if command in hid_commands else None

    if command in VIDEO_COMMANDS and not video:
        raise PixyError("EMEET PIXY video device not found")
    if command in hid_commands and not hid:
        raise PixyError("EMEET PIXY HID device not found")

    if command == "privacy-toggle":
        command = "privacy-off" if privacy_enabled() else "privacy-on"
    if command == "tracking-toggle":
        command = "tracking-off" if tracking_enabled() else "tracking-on"

    if command == "privacy-on":
        return enable_privacy(hid, video)
    if command == "privacy-off":
        return disable_privacy(hid, video)
    if command in ("tracking-on", "tracking-off"):
        return set_tracking_preference(hid, command == "tracking-on")
    if command == "idle":
        set_tracking(hid, 0x00)
        return "Tracking OFF (idle)"
    if command == "track":
        set_tracking(hid, 0x01)
        return "Tracking ON"
    if command == "privacy":
        set_tracking(hid, 0x02)
        return "Privacy mode ON"
    if command == "gesture-on":
        set_gesture(hid, True)
        return "Gesture control ON"
    if command == "gesture-off":
        set_gesture(hid, False)
        return "Gesture control OFF"
    if command == "audio":
        if value not in {"nc", "live", "org"}:
            raise PixyError("Usage: audio nc|live|org")
        modes = {"nc": 0x01, "live": 0x02, "org": 0x03}
        set_audio_mode(hid, modes[value])
        return f"Audio: {value.upper()} mode"
    if command == "auto-privacy":
        seconds = int(value) if value is not None else 10
        set_auto_privacy(hid, seconds)
        return "Auto-privacy OFF" if seconds == 0 else f"Auto-privacy ON ({seconds}s)"
    if command == "flicker":
        if value not in {"off", "50", "60"}:
            raise PixyError("Usage: flicker off|50|60")
        values = {"off": 0, "50": 1, "60": 2}
        set_control(video, "power_line_frequency", values[value])
        return f"Anti-flicker: {value}"
    if command == "left":
        cur = get_control(video, "pan_absolute")
        set_control(video, "pan_absolute", clamp(cur - STEP, PAN_MIN, PAN_MAX))
        return ""
    if command == "right":
        cur = get_control(video, "pan_absolute")
        set_control(video, "pan_absolute", clamp(cur + STEP, PAN_MIN, PAN_MAX))
        return ""
    if command == "up":
        cur = get_control(video, "tilt_absolute")
        set_control(video, "tilt_absolute", clamp(cur + STEP, TILT_MIN, TILT_MAX))
        return ""
    if command == "down":
        cur = get_control(video, "tilt_absolute")
        set_control(video, "tilt_absolute", clamp(cur - STEP, TILT_MIN, TILT_MAX))
        return ""
    if command == "zoom-in":
        cur = get_control(video, "zoom_absolute")
        set_control(video, "zoom_absolute", clamp(cur + 10, ZOOM_MIN, ZOOM_MAX))
        return ""
    if command == "zoom-out":
        cur = get_control(video, "zoom_absolute")
        set_control(video, "zoom_absolute", clamp(cur - 10, ZOOM_MIN, ZOOM_MAX))
        return ""
    if command == "center":
        apply_position(video, {"pan": 0, "tilt": 0, "zoom": ZOOM_MIN})
        return "Centered"
    if command in ("pan", "tilt"):
        apply_position(video, {command: int(value or 0)})
        return ""
    if command == "zoom":
        apply_position(video, {"zoom": int(value or ZOOM_MIN)})
        return ""
    if command == "status":
        return status_text(video)

    raise PixyError(f"Unknown command: {command}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="EMEET PIXY Linux control backend")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("value", nargs="?")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    args = build_parser().parse_args(argv)
    try:
        output = execute(args.command, args.value)
    except (PixyError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if output:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
