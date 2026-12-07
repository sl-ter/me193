#!/usr/bin/env bash
# Revert install.sh: stop autostarting final-q and give board-status its boot slot
# back. Run ON THE BOARD, as root:
#
#     sudo bash /home/arduino/uninstall.sh
#
set -euo pipefail
systemctl disable final-q-autostart.service 2>/dev/null || true
rm -f /etc/systemd/system/final-q-autostart.service
systemctl enable board-status-autostart.service 2>/dev/null || true
systemctl daemon-reload
echo "Reverted: board-status autostarts again; final-q autostart removed."
echo "(This does not stop final-q if it is running now.)"
