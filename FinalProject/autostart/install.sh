#!/usr/bin/env bash
# Install final-q autostart on the UNO Q. Run ON THE BOARD, as root:
#
#     sudo bash /home/arduino/install.sh
#
# The board runs one STM32-owning app at a time, so making final-q the boot app
# means board-status can't also autostart — this disables board-status-autostart
# (you lose the IP-on-matrix scroll at boot; you reach the board over USB anyway).
# Fully reversible with uninstall.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
UNIT="$HERE/final-q-autostart.service"

[ -f "$UNIT" ] || { echo "ERROR: final-q-autostart.service not found next to this script ($HERE)"; exit 1; }

install -m 644 "$UNIT" /etc/systemd/system/final-q-autostart.service
systemctl disable board-status-autostart.service 2>/dev/null || true
systemctl daemon-reload
systemctl enable final-q-autostart.service

echo
echo "Done. On next boot final-q starts automatically (board-status autostart off)."
echo "Enabled state:"
systemctl is-enabled final-q-autostart.service board-status-autostart.service 2>&1 | sed 's/^/  /' || true
echo "Tip: test now without rebooting ->  sudo systemctl start final-q-autostart.service"
