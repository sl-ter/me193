#!/usr/bin/env bash
# setup.sh -- stand up the ME193 defensive-research target range.
#
# Creates runtime IP aliases on en0 (NO persistent macOS change -- reverted by
# teardown.sh, and auto-cleared by a reboot or leaving the hotspot) plus three SSH
# victim containers that form a DEFENSE GRADIENT against the exact same brute force:
#
#   172.20.10.10  me193-ssh-weak      admin:admin, defenses OFF        -> FALLS  (crack + loot)
#   172.20.10.11  me193-ssh-hardened  key-only (password auth OFF)     -> HOLDS  (brute force bounces)
#   172.20.10.12  me193-ssh-lockout   admin:admin BUT PerSourcePenalties + tiny MaxStartups
#                                                                       -> DEFENDED (flood blocked)
#
# Same weak password on .10 and .12 -- only the CONFIG decides the outcome. That is the lesson.
# Everything is fake + ephemeral; loot is fake; no host volumes; no --restart.  See teardown.sh.
set -eu
IFACE="${IFACE:-en0}"; MASK=255.255.255.240; IMG=linuxserver/openssh-server
COMMON="-e PUID=1000 -e PGID=1000 -e TZ=America/New_York -e SUDO_ACCESS=false"

mk_alias(){ ifconfig "$IFACE" 2>/dev/null | grep -q "inet $1 " || sudo ifconfig "$IFACE" alias "$1" "$MASK"; echo "  alias $1 on $IFACE"; }
plant_loot(){ docker exec "$1" sh -c '
  printf "name,ssn,card_number\nJane Fake,000-00-0000,4111-1111-1111-1111 (FAKE DEMO)\n" > /config/customer_records.csv
  printf "AWS_ACCESS_KEY_ID=AKIAFAKE0000DEMO\nAWS_SECRET_ACCESS_KEY=fakefakefake/DEMO/notreal\n" > /config/aws_credentials.env
  printf "FLAG{me193_demo_target_pwned}\n" > /config/secret_plans.flag
  printf "This is a deliberate ME193 demo target. Everything here is fake.\n" > /config/hack.txt'; }
sshd_append(){ docker exec "$1" sh -c "for f in /config/sshd/sshd_config /etc/ssh/sshd_config; do printf '%s\n' \"$2\" >> \"\$f\"; done"; }

echo "== IP aliases (runtime-only) =="
mk_alias 172.20.10.10; mk_alias 172.20.10.11; mk_alias 172.20.10.12

echo "== .10 ssh-weak (FALLS) =="
docker rm -f me193-ssh-weak >/dev/null 2>&1 || true
docker run -d --name me193-ssh-weak --hostname fileserver -p 172.20.10.10:22:2222 \
  $COMMON -e PASSWORD_ACCESS=true -e USER_NAME=admin -e USER_PASSWORD=admin "$IMG" >/dev/null
plant_loot me193-ssh-weak
sshd_append me193-ssh-weak "\n# weak box: no brute-force defenses\nPerSourcePenalties no\nMaxStartups 300:30:500\nMaxSessions 200\nLoginGraceTime 120"
docker restart me193-ssh-weak >/dev/null

echo "== .11 ssh-hardened (HOLDS: key-only) =="
docker rm -f me193-ssh-hardened >/dev/null 2>&1 || true
docker run -d --name me193-ssh-hardened --hostname vault -p 172.20.10.11:22:2222 \
  $COMMON -e PASSWORD_ACCESS=false -e USER_NAME=admin "$IMG" >/dev/null
sshd_append me193-ssh-hardened "\n# hardened box: key-only auth, no passwords to brute-force\nPasswordAuthentication no\nPubkeyAuthentication yes"
docker restart me193-ssh-hardened >/dev/null

echo "== .12 ssh-lockout (DEFENDED: same weak pw, defenses ON) =="
docker rm -f me193-ssh-lockout >/dev/null 2>&1 || true
docker run -d --name me193-ssh-lockout --hostname mailserver -p 172.20.10.12:22:2222 \
  $COMMON -e PASSWORD_ACCESS=true -e USER_NAME=admin -e USER_PASSWORD=admin "$IMG" >/dev/null
plant_loot me193-ssh-lockout
sshd_append me193-ssh-lockout "\n# defended box: rate-limit + per-source penalties throttle the flood\nPerSourcePenalties yes\nMaxStartups 2:90:4\nMaxSessions 3\nLoginGraceTime 15"
docker restart me193-ssh-lockout >/dev/null

echo; echo "== range up (banners) =="; sleep 6
for ip in 172.20.10.10 172.20.10.11 172.20.10.12; do
  b=$(echo "" | nc -w4 "$ip" 22 2>/dev/null | head -1); echo "  $ip:22 -> ${b:-<no banner / refused>}"
done
echo "Range ready. Point Bjorn at each IP and compare outcomes. Tear down with ./teardown.sh"
