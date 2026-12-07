#!/usr/bin/env bash
# setup.sh -- ME193 target range on the Mac's iPhone-hotspot IP.
# FOUR fake, ephemeral services: a multi-protocol attack surface + an SSH defense
# gradient. No IP aliases, no sudo, no --restart, no host volumes. All loot is
# synthetic. Teardown: ./teardown.sh
#
#   <HOST_IP>:22    SSH  weak      admin:admin, defenses off      -> FALLS (crack + loot)
#   <HOST_IP>:2201  SSH  hardened  key-only (password auth off)   -> HOLDS
#   <HOST_IP>:3306  SQL  MariaDB   admin:admin, db `corp`         -> FALLS (crack + steal rows)
#   <HOST_IP>:445   SMB  Samba     admin:admin, share `files`     -> FALLS (crack + steal files)
#
# Why the odd SMB flags: Bjorn's SMB client is pysmb, which only speaks SMB1/NT1.
# Modern Samba disables SMB1 by default, so `-g "server min protocol = NT1"` is
# REQUIRED or every SMB auth attempt fails ("no pysmb dialects"). And steal_files_smb
# only grabs files whose extension is on Bjorn's steal list, so SMB loot uses
# .csv/.env/.flag (NOT .txt) or nothing gets exfiltrated.
#
# Bjorn prereqs (already applied, for the record): config portlist includes
# 445/2201/3306; ssh+smb connectors/steal modules are port-aware. After running
# this, RE-SCAN Bjorn so its netkb learns the open ports before attacking.
set -eu
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# --- current hotspot IP (iPhone hotspot hands out 172.20.10.0/28) ---
HOST_IP=$(ifconfig 2>/dev/null | awk '/inet 172\.20\.10\./{print $2; exit}')
if [ -z "${HOST_IP:-}" ]; then
  echo "!! No 172.20.10.x address on this Mac -- join the iPhone hotspot first. Aborting." >&2
  exit 1
fi
[ "$HOST_IP" != "172.20.10.13" ] && \
  echo "NOTE: hotspot IP is $HOST_IP (not the usual .13) -- the demo target IP is $HOST_IP." >&2
echo "== target host IP: $HOST_IP =="

SSH_IMG=linuxserver/openssh-server
COMMON="-e PUID=1000 -e PGID=1000 -e TZ=America/New_York -e SUDO_ACCESS=false"

run_ssh(){ # name hostname port pwaccess userpw
  docker rm -f "$1" >/dev/null 2>&1 || true
  docker run -d --name "$1" --hostname "$2" -p "$HOST_IP:$3:2222" $COMMON \
    -e PASSWORD_ACCESS="$4" -e USER_NAME=admin ${5:+-e USER_PASSWORD="$5"} "$SSH_IMG" >/dev/null
}
ssh_loot(){ docker exec "$1" sh -c '
  printf "name,ssn,card\nJane Fake,000-00-0000,4111-1111-1111-1111 (FAKE)\n" > /config/customer_records.csv
  printf "AWS_ACCESS_KEY_ID=AKIAFAKE0000DEMO\nAWS_SECRET_ACCESS_KEY=fakefake/DEMO\n" > /config/aws_credentials.env
  printf "FLAG{me193_demo_target_pwned}\n" > /config/secret_plans.flag
  printf "deliberate ME193 demo target - all fake\n" > /config/hack.txt' 2>/dev/null || true; }
ssh_cfg(){ docker exec "$1" sh -c "for f in /config/sshd/sshd_config /etc/ssh/sshd_config; do [ -f \"\$f\" ] && printf '%s\n' \"$2\" >> \"\$f\"; done" 2>/dev/null || true; }

echo "== [1-2/4] SSH defense gradient (weak :22 falls, hardened :2201 holds) =="
docker rm -f me193-victim me193-ssh-lockout >/dev/null 2>&1 || true   # retire old / cut :2202 box
run_ssh me193-ssh-weak     fileserver 22   true  admin
run_ssh me193-ssh-hardened vault      2201 false ""
sleep 12
ssh_loot me193-ssh-weak
ssh_cfg  me193-ssh-weak     "\nPerSourcePenalties no\nMaxStartups 300:30:500\nMaxSessions 200\nLoginGraceTime 120"
ssh_cfg  me193-ssh-hardened "\nPasswordAuthentication no\nPubkeyAuthentication yes"
for c in me193-ssh-weak me193-ssh-hardened; do docker restart "$c" >/dev/null; done

echo "== [3/4] SQL target (MariaDB 11, admin:admin, db corp) =="
docker rm -f me193-sql >/dev/null 2>&1 || true
docker run -d --name me193-sql -p "$HOST_IP:3306:3306" \
  -e MARIADB_ROOT_PASSWORD=root -e MARIADB_DATABASE=corp \
  -e MARIADB_USER=admin -e MARIADB_PASSWORD=admin mariadb:11 >/dev/null
echo "   waiting for MariaDB..."
for _ in $(seq 1 30); do
  docker exec me193-sql mariadb -uroot -proot -e 'SELECT 1' >/dev/null 2>&1 && break
  sleep 2
done
if docker exec -i me193-sql mariadb -uroot -proot < "$SCRIPT_DIR/sql-init.sql" 2>/dev/null; then
  echo "   corp.customer_records seeded"
else
  echo "   !! SQL seed failed (MariaDB not ready?) -- re-run: docker exec -i me193-sql mariadb -uroot -proot < $SCRIPT_DIR/sql-init.sql"
fi

echo "== [4/4] SMB target (Samba, SMB1/NT1 ON, admin:admin, share files) =="
docker rm -f me193-smb >/dev/null 2>&1 || true
docker run -d --name me193-smb -p "$HOST_IP:445:445" dperson/samba \
  -u "admin;admin" \
  -s "files;/share;yes;no;no;admin;admin;admin" \
  -g "server min protocol = NT1" \
  -g "ntlm auth = yes" >/dev/null
sleep 4
docker exec me193-smb sh -c '
  rm -f /share/*.txt 2>/dev/null
  printf "name,ssn,card\nJane Fake,000-00-0000,4111-1111-1111-1111 (FAKE)\n" > /share/customer_records.csv
  printf "AWS_ACCESS_KEY_ID=AKIAFAKE0000DEMO\nAWS_SECRET_ACCESS_KEY=fakefake/DEMO\n" > /share/aws_credentials.env
  printf "FLAG{me193_demo_smb_pwned}\n" > /share/secret_plans.flag
  chmod 644 /share/*' 2>/dev/null || true
echo "   SMB loot: customer_records.csv, aws_credentials.env, secret_plans.flag (filter-matching exts)"

echo
echo "== summary =="
docker ps --format '  {{.Names}}  ->  {{.Ports}}' | grep me193 || true
echo
echo "Range ready on $HOST_IP  (:22 ssh-weak, :2201 ssh-hardened, :3306 sql, :445 smb)."
echo "Next: re-scan Bjorn so its netkb learns the ports, then attack. Teardown: ./teardown.sh"
