#!/usr/bin/env bash
# teardown.sh -- fully revert EVERY macOS-side change the ME193 demo range makes.
# Safe to run anytime, as many times as you like. Reverts to a clean machine.
#
# What this demo ever creates on the Mac (and nothing else):
#   1. Docker victim containers (ephemeral, no --restart, no host volumes, loot is fake)
#   2. IP aliases on en0 (RUNTIME ONLY -- no config file / plist / launchd / firewall touched;
#      they auto-vanish on reboot or on leaving the hotspot anyway)
# The macOS firewall, Remote Login, system users and /etc are NEVER touched by the demo.

set -u
IFACE="${IFACE:-en0}"
CONTAINERS=(me193-victim me193-ssh-weak me193-ssh-hardened me193-ssh-lockout me193-ftp-weak me193-sql me193-smb)
ALIASES=(172.20.10.10 172.20.10.11 172.20.10.12)

echo "== removing victim containers =="
for c in "${CONTAINERS[@]}"; do
  docker rm -f "$c" >/dev/null 2>&1 && echo "  removed container $c"
done

echo "== removing IP aliases on $IFACE =="
for ip in "${ALIASES[@]}"; do
  if ifconfig "$IFACE" 2>/dev/null | grep -q "inet $ip "; then
    sudo ifconfig "$IFACE" -alias "$ip" && echo "  removed alias $ip"
  fi
done

echo
echo "== verify clean state =="
echo "-- $IFACE IPv4 (should be ONLY your DHCP lease) --"
ifconfig "$IFACE" | grep "inet " || echo "  (no IPv4 -- not on a network)"
echo "-- running containers (should be empty) --"
docker ps --format '{{.Names}}' 2>/dev/null || echo "  (docker not running)"
echo "-- listeners on :22 (should be empty) --"
lsof -nP -iTCP:22 -sTCP:LISTEN 2>/dev/null || echo "  none"

echo
echo "Done. Reboot or leaving the hotspot also clears any stray aliases automatically."
