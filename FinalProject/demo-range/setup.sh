#!/usr/bin/env bash
# setup.sh -- ME193 target range: three SSH services on the Mac's hotspot IP
# (172.20.10.13), forming a DEFENSE GRADIENT against the SAME brute force.
# No IP aliases, no sudo (Docker Desktop won't forward to aliased host IPs, but the
# real .13 IP + distinct ports works fine).
#
#   172.20.10.13:22    weak      admin:admin, defenses off          -> FALLS (crack + loot)
#   172.20.10.13:2201  hardened  key-only (password auth off)        -> HOLDS
#   172.20.10.13:2202  lockout   admin:admin + PerSourcePenalties    -> THROTTLED
#
# Bjorn prerequisites (already applied; here for the record):
#   - config portlist includes 2201, 2202
#   - ssh_connector.py / steal_files_ssh.py are PORT-AWARE (don't hardcode :22)
# Everything is fake + ephemeral (no --restart, no host volumes). Teardown: ./teardown.sh
set -eu
IMG=linuxserver/openssh-server
COMMON="-e PUID=1000 -e PGID=1000 -e TZ=America/New_York -e SUDO_ACCESS=false"

run_box(){ # name hostname port pwaccess userpw
  docker rm -f "$1" >/dev/null 2>&1 || true
  docker run -d --name "$1" --hostname "$2" -p "172.20.10.13:$3:2222" $COMMON \
    -e PASSWORD_ACCESS="$4" -e USER_NAME=admin ${5:+-e USER_PASSWORD="$5"} "$IMG" >/dev/null
}
loot(){ docker exec "$1" sh -c '
  printf "name,ssn,card\nJane Fake,000-00-0000,4111-1111-1111-1111 (FAKE)\n" > /config/customer_records.csv
  printf "AWS_ACCESS_KEY_ID=AKIAFAKE0000DEMO\nAWS_SECRET_ACCESS_KEY=fakefake/DEMO\n" > /config/aws_credentials.env
  printf "FLAG{me193_demo_target_pwned}\n" > /config/secret_plans.flag
  printf "deliberate ME193 demo target - all fake\n" > /config/hack.txt' 2>/dev/null || true; }
cfg(){ docker exec "$1" sh -c "for f in /config/sshd/sshd_config /etc/ssh/sshd_config; do [ -f \"\$f\" ] && printf '%s\n' \"$2\" >> \"\$f\"; done" 2>/dev/null || true; }

echo "== creating the three services =="
docker rm -f me193-victim >/dev/null 2>&1 || true     # retire the old single-box name
run_box me193-ssh-weak     fileserver 22   true  admin
run_box me193-ssh-hardened vault      2201 false ""
run_box me193-ssh-lockout  mailserver 2202 true  admin

echo "== waiting for container init, then applying sshd configs =="
sleep 12
loot me193-ssh-weak
cfg  me193-ssh-weak     "\nPerSourcePenalties no\nMaxStartups 300:30:500\nMaxSessions 200\nLoginGraceTime 120"
cfg  me193-ssh-hardened "\nPasswordAuthentication no\nPubkeyAuthentication yes"
loot me193-ssh-lockout
cfg  me193-ssh-lockout  "\nPerSourcePenalties yes\nMaxStartups 10:50:30\nMaxSessions 3\nLoginGraceTime 15"
for c in me193-ssh-weak me193-ssh-hardened me193-ssh-lockout; do docker restart "$c" >/dev/null; done

sleep 7
echo "== banners =="
for p in 22 2201 2202; do b=$(echo "" | nc -w4 172.20.10.13 "$p" 2>/dev/null | head -1); echo "  .13:$p -> ${b:-<no banner / penalized>}"; done
echo "Range ready. Point Bjorn at 172.20.10.13 and attack each port. Teardown: ./teardown.sh"
