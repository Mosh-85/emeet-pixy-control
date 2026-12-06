#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
    echo "Run ./uninstall.sh as your normal desktop user, not as root." >&2
    exit 1
fi

DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_HOME="$DATA_HOME/emeet-pixy-control"
DESKTOP_FILE="$DATA_HOME/applications/emeet-pixy-control.desktop"
TEST_DESKTOP_FILE="$DATA_HOME/applications/emeet-pixy-control-foreground.desktop"
ICON_FILE="$DATA_HOME/icons/hicolor/scalable/apps/emeet-pixy-control.svg"
BIN_DIR=${XDG_BIN_HOME:-"$HOME/.local/bin"}
STATE_DIR="${XDG_STATE_HOME:-"$HOME/.local/state"}/emeet-pixy-control"
USER_SERVICE_FILE="$HOME/.config/systemd/user/emeet-pixy-control.service"

if systemctl --user --version >/dev/null 2>&1; then
    systemctl --user disable --now emeet-pixy-control.service >/dev/null 2>&1 || true
fi
rm -f "$USER_SERVICE_FILE"
if systemctl --user --version >/dev/null 2>&1; then
    systemctl --user daemon-reload || true
fi

if [[ -f /etc/systemd/system/emeet-pixy-virtual-camera.service ]]; then
    sudo systemctl disable --now emeet-pixy-virtual-camera.service
    sudo rm -f /etc/systemd/system/emeet-pixy-virtual-camera.service \
        /usr/local/lib/emeet-pixy-control/virtual-camera-device
    sudo systemctl daemon-reload
fi
sudo rm -f /etc/udev/rules.d/70-emeet-pixy.rules
sudo udevadm control --reload-rules

rm -rf "$APP_HOME"
rm -f "$DESKTOP_FILE" "$TEST_DESKTOP_FILE" "$ICON_FILE"
rm -f "$BIN_DIR/emeet-pixy-privacy-toggle" \
    "$BIN_DIR/emeet-pixy-privacy-on" \
    "$BIN_DIR/emeet-pixy-privacy-off"

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

if [[ ${1:-} == "--purge" ]]; then
    rm -rf "$HOME/.config/emeet-pixy" "$STATE_DIR"
    echo "Removed saved camera settings."
fi

echo "EMEET PIXY Control removed. System packages were left installed."
