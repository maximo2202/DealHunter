#!/bin/bash
# DealHunter Pro - Oracle Cloud Always Free Deployment
set -e

DEALHUNTER_USER="dealhunter"
DEALHUNTER_DIR="/opt/dealhunter"
PYTHON_VERSION="3.11"
DOMAIN="${DOMAIN:-}"  # optional domain for HTTPS
TAILSCALE_AUTH_KEY="${TAILSCALE_AUTH_KEY:-}"

echo "=== DealHunter Pro Oracle Cloud Setup ==="

if [[ $EUID -ne 0 ]]; then
  echo "Run as root (sudo)"; exit 1
fi

apt-get update && apt-get upgrade -y
apt-get install -y python3 python3-venv python3-pip git nginx certbot python3-certbot-nginx ufw

# user
if ! id "$DEALHUNTER_USER" &>/dev/null; then
  useradd -r -m -s /bin/bash "$DEALHUNTER_USER"
fi

mkdir -p "$DEALHUNTER_DIR"
chown "$DEALHUNTER_USER:$DEALHUNTER_USER" "$DEALHUNTER_DIR"

# clone/copy
cd "$DEALHUNTER_DIR"
if [ -d ".git" ]; then
  sudo -u "$DEALHUNTER_USER" git pull
else
  echo "Copy your repo to $DEALHUNTER_DIR then re-run"; 
fi

sudo -u "$DEALHUNTER_USER" python3 -m venv .venv
sudo -u "$DEALHUNTER_USER" .venv/bin/pip install --upgrade pip
sudo -u "$DEALHUNTER_USER" .venv/bin/pip install -e .

mkdir -p "$DEALHUNTER_DIR/data" "$DEALHUNTER_DIR/logs" "$DEALHUNTER_DIR/config"
chown -R "$DEALHUNTER_USER:$DEALHUNTER_USER" "$DEALHUNTER_DIR/data" "$DEALHUNTER_DIR/logs"

# Tailscale
if ! command -v tailscale &>/dev/null; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
if [ -n "$TAILSCALE_AUTH_KEY" ]; then
  tailscale up --authkey "$TAILSCALE_AUTH_KEY" --ssh
fi

# env file
if [ ! -f "$DEALHUNTER_DIR/.env" ]; then
  API_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
  cat > "$DEALHUNTER_DIR/.env" << EOF
DEALHUNTER_EMAIL_USER=
DEALHUNTER_EMAIL_PASS=
DEALHUNTER_EMAIL_TO=
DEALHUNTER_API_KEY=$API_KEY
DEALHUNTER_DB_PATH=$DEALHUNTER_DIR/data/deals.db
DEALHUNTER_LOG_LEVEL=INFO
MAX_CONCURRENT_SCRAPERS=3
EOF
  chown "$DEALHUNTER_USER:$DEALHUNTER_USER" "$DEALHUNTER_DIR/.env"
  echo "Generated API key: $API_KEY (save it)"
fi

# systemd
cp "$DEALHUNTER_DIR/dealhunter.service" /etc/systemd/system/dealhunter.service
systemctl daemon-reload
systemctl enable dealhunter

# nginx reverse proxy
cat > /etc/nginx/sites-available/dealhunter << 'EOF'
server {
    listen 80;
    server_name _;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
EOF
ln -sf /etc/nginx/sites-available/dealhunter /etc/nginx/sites-enabled/dealhunter
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

# HTTPS via certbot if domain provided
if [ -n "$DOMAIN" ]; then
  certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "${DEALHUNTER_EMAIL_TO:-admin@example.com}" || true
fi

# firewall
ufw allow 22/tcp || true
ufw allow 80/tcp || true
ufw allow 443/tcp || true
ufw --force enable || true

echo "=== Setup complete ==="
echo "Edit $DEALHUNTER_DIR/.env with email creds, then: systemctl start dealhunter"
