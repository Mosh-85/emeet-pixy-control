#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
    echo "Run ./install.sh as your normal desktop user, not as root." >&2
    exit 1
fi

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_HOME="$DATA_HOME/emeet-pixy-control"
VENV="$APP_HOME/venv"
DESKTOP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"
BIN_DIR=${XDG_BIN_HOME:-"$HOME/.local/bin"}
DESKTOP_FILE="$DESKTOP_DIR/emeet-pixy-control.desktop"
ICON_FILE="$ICON_DIR/emeet-pixy-control.svg"
USER_SERVICE_DIR="$HOME/.config/systemd/user"
USER_SERVICE_FILE="$USER_SERVICE_DIR/emeet-pixy-control.service"

need=()
for cmd in python3 v4l2-ctl systemctl; do
    command -v "$cmd" >/dev/null 2>&1 || need+=("$cmd")
done

if ((${#need[@]})); then
    echo "Missing required commands: ${need[*]}" >&2
    echo >&2
    if command -v pacman >/dev/null 2>&1; then
        echo "Arch/CachyOS prerequisites:" >&2
        echo "  sudo pacman -S --needed python python-pip v4l-utils" >&2
    elif command -v apt >/dev/null 2>&1; then
        echo "Debian/Ubuntu prerequisites:" >&2
        echo '  sudo apt install python3 python3-venv v4l-utils' >&2
    elif command -v dnf >/dev/null 2>&1; then
        echo "Fedora prerequisites: sudo dnf install python3 python3-pip v4l-utils" >&2
    fi
    exit 1
fi

if ! python3 -m venv --help >/dev/null 2>&1; then
    echo "Python venv support is required (often package python3-venv)." >&2
    exit 1
fi

mkdir -p "$APP_HOME" "$DESKTOP_DIR" "$ICON_DIR" "$BIN_DIR" "$USER_SERVICE_DIR"

if systemctl --user is-active --quiet emeet-pixy-control.service; then
    systemctl --user stop emeet-pixy-control.service
fi

if [[ -f /etc/systemd/system/emeet-pixy-virtual-camera.service ]]; then
    echo "Removing the old EMEET PIXY virtual-camera service."
    sudo systemctl disable --now emeet-pixy-virtual-camera.service
    sudo rm -f /etc/systemd/system/emeet-pixy-virtual-camera.service \
        /usr/local/lib/emeet-pixy-control/virtual-camera-device
    sudo systemctl daemon-reload
fi

python_version=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
# A distro upgrade (e.g. Fedora 44 -> 45) can move python3 to a new minor
# version, leaving the old venv without its packages. Recreate it in that case.
if [[ ! -d "$VENV/lib/python$python_version" ]]; then
    if [[ -d "$VENV" ]]; then
        echo "Python changed to $python_version; recreating $VENV" >&2
    fi
    python3 -m venv --clear "$VENV"
fi

"$VENV/bin/python" -m pip install --upgrade "$ROOT"

install -m 0644 "$ROOT/assets/emeet-pixy-control.svg" "$ICON_FILE"

exec_path="$VENV/bin/emeet-pixy-control"

sed "s#@EXEC@#$exec_path#g" "$ROOT/deploy/emeet-pixy-control.desktop.in" > "$DESKTOP_FILE"
chmod 0644 "$DESKTOP_FILE"
rm -f "$DESKTOP_DIR/emeet-pixy-control-foreground.desktop"

rm -f "$BIN_DIR/emeet-pixy-privacy-toggle" \
    "$BIN_DIR/emeet-pixy-privacy-on" \
    "$BIN_DIR/emeet-pixy-privacy-off"
install -m 0755 "$ROOT/deploy/emeet-pixy-privacy-toggle" "$BIN_DIR/emeet-pixy-privacy-toggle"

cat > "$USER_SERVICE_FILE" <<SERVICE
[Unit]
Description=EMEET PIXY Control background service
PartOf=graphical-session.target
After=graphical-session.target
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
Type=simple
ExecStart=$exec_path --background
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
SERVICE
chmod 0644 "$USER_SERVICE_FILE"

sudo install -m 0644 "$ROOT/deploy/70-emeet-pixy.rules" /etc/udev/rules.d/70-emeet-pixy.rules

sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw || true

if getent group video >/dev/null 2>&1 && ! id -nG "$USER" | tr ' ' '\n' | grep -qx video; then
    sudo usermod -aG video "$USER"
    echo "Added $USER to the video group. Log out and back in for the change to take effect." >&2
fi

if systemctl --user --version >/dev/null 2>&1; then
    systemctl --user daemon-reload
    # reenable also drops the default.target link left by older installs.
    systemctl --user reenable emeet-pixy-control.service
    systemctl --user restart emeet-pixy-control.service
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

cat <<MSG

EMEET PIXY Control installed.

Launch it from your application menu: EMEET PIXY Control
Foreground testing remains available with:
  $exec_path --foreground
Background autostart: enabled for your user session
Quick privacy actions:
  $BIN_DIR/emeet-pixy-privacy-toggle
CLI backend: $VENV/bin/emeet-pixy-cli

If HID controls are denied, unplug/replug the PIXY once (or log out/in).
Select the physical EMEET PIXY in your video applications.
MSG
