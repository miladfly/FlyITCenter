#!/usr/bin/env bash
# Install or update Fly IT Center on a Linux server that already runs nginx.
# Usage (from the extracted Fly-IT-Center folder):
#   sudo bash deploy/install.sh it.example.com [port]
set -euo pipefail
DOMAIN="${1:?Give the domain, e.g. it.example.com}"
PORT="${2:-8701}"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/fly-it-center
DATA=/var/lib/fly-it

[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
[ -f "$SRC/backend/app.py" ] && [ -f "$SRC/dist/index.html" ] || { echo "Run this from the extracted Fly-IT-Center folder."; exit 1; }
command -v nginx >/dev/null || { echo "nginx is not installed."; exit 1; }
command -v curl >/dev/null || { echo "curl is missing: sudo apt install curl"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Python 3.10 or newer is needed (Ubuntu 22.04+, Debian 12+)."; exit 1; }
python3 -c 'import ensurepip' 2>/dev/null || { echo "python3-venv is missing: sudo apt install python3-venv"; exit 1; }
if ss -ltn "sport = :$PORT" | grep -q LISTEN && ! systemctl is-active --quiet fly-it; then
  echo "Port $PORT is already used by another program. Pick another: sudo bash deploy/install.sh $DOMAIN 8702"; exit 1
fi

id flyit >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin flyit
install -d -o flyit -g flyit -m 0700 "$DATA"
install -d -m 0755 "$APP"
# Copy only the program; data lives in $DATA and is never overwritten.
rm -rf "$APP/backend" "$APP/dist"
cp -r "$SRC/backend" "$SRC/dist" "$SRC/requirements.txt" "$APP/"
# Zip tools can drop file modes; the service user must be able to read the program.
chown -R root:root "$APP/backend" "$APP/dist" "$APP/requirements.txt"
chmod -R u=rwX,go=rX "$APP/backend" "$APP/dist" "$APP/requirements.txt"
[ -x "$APP/.venv/bin/python" ] || python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install --quiet --upgrade pip
"$APP/.venv/bin/pip" install --quiet -r "$APP/requirements.txt"

sed "s/__PORT__/$PORT/" "$SRC/deploy/fly-it.service" > /etc/systemd/system/fly-it.service
systemctl daemon-reload
systemctl enable --quiet fly-it
systemctl restart fly-it

SITE=/etc/nginx/sites-available/fly-it.conf
[ -d /etc/nginx/sites-available ] || SITE=/etc/nginx/conf.d/fly-it.conf
LINK=/etc/nginx/sites-enabled/fly-it.conf
CREATED=0
if [ -f "$SITE" ]; then
  echo "Keeping existing nginx file $SITE (it may hold the certificate lines)."
else
  sed -e "s/__DOMAIN__/$DOMAIN/" -e "s/__PORT__/$PORT/" "$SRC/deploy/nginx-fly-it.conf" > "$SITE"
  if [ -d /etc/nginx/sites-enabled ]; then ln -sf "$SITE" "$LINK"; fi
  CREATED=1
fi
# Never reload nginx with a broken config: the other sites on this server depend on it.
if ! nginx -t; then
  if [ "$CREATED" = 1 ]; then rm -f "$SITE" "$LINK"; echo "Removed the new nginx file again."; fi
  echo "nginx config test failed; nginx was not reloaded. Other sites are unchanged."
  exit 1
fi
systemctl reload nginx

for _ in $(seq 1 40); do
  curl -fs "http://127.0.0.1:$PORT/api/status" >/dev/null && break; sleep 0.5
done
curl -fs "http://127.0.0.1:$PORT/api/status" >/dev/null || { echo "The app did not start. See: journalctl -u fly-it -n 50"; exit 1; }
echo
echo "Fly IT Center is running on 127.0.0.1:$PORT behind nginx for $DOMAIN."
echo "Next, get the HTTPS certificate:  sudo certbot --nginx -d $DOMAIN"
if [ -f "$DATA/bootstrap.txt" ]; then
  echo "First-run setup key: $(cat "$DATA/bootstrap.txt")"
fi
