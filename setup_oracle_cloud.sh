#!/bin/bash
# DealHunter Oracle Cloud / Linux Deployment Script
# Run as root or with sudo

set -e

DEALHUNTER_USER="dealhunter"
DEALHUNTER_DIR="/opt/dealhunter"
REPO_URL="https://github.com/yourusername/dealhunter.git"  # Change to your repo
PYTHON_VERSION="3.11"

echo "=== DealHunter Oracle Cloud Setup ==="

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   echo "This script must be run as root (use sudo)"
   exit 1
fi

# Update system
echo "Updating system packages..."
apt-get update && apt-get upgrade -y

# Install dependencies
echo "Installing dependencies..."
apt-get install -y python3 python3-venv python3-pip git logrotate

# Create user
if ! id "$DEALHUNTER_USER" &>/dev/null; then
    echo "Creating user: $DEALHUNTER_USER"
    useradd -r -m -s /bin/bash "$DEALHUNTER_USER"
fi

# Create project directory
echo "Setting up project directory: $DEALHUNTER_DIR"
mkdir -p "$DEALHUNTER_DIR"
chown "$DEALHUNTER_USER:$DEALHUNTER_USER" "$DEALHUNTER_DIR"

# Clone repository (or copy files)
echo "Cloning repository..."
cd "$DEALHUNTER_DIR"
if [ -d ".git" ]; then
    sudo -u "$DEALHUNTER_USER" git pull
else
    sudo -u "$DEALHUNTER_USER" git clone "$REPO_URL" .
fi

# Create virtual environment
echo "Creating virtual environment..."
sudo -u "$DEALHUNTER_USER" python3 -m venv .venv
sudo -u "$DEALHUNTER_USER" .venv/bin/pip install --upgrade pip
sudo -u "$DEALHUNTER_USER" .venv/bin/pip install -e .

# Create data and logs directories
mkdir -p "$DEALHUNTER_DIR/data" "$DEALHUNTER_DIR/logs"
chown -R "$DEALHUNTER_USER:$DEALHUNTER_USER" "$DEALHUNTER_DIR/data" "$DEALHUNTER_DIR/logs"

# Install systemd service
echo "Installing systemd service..."
cp dealhunter.service /etc/systemd/system/dealhunter.service
systemctl daemon-reload
systemctl enable dealhunter

# Setup logrotate
echo "Configuring logrotate..."
cat > /etc/logrotate.d/dealhunter << 'EOF'
/opt/dealhunter/logs/dealhunter.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 644 dealhunter dealhunter
    sharedscripts
    postrotate
        systemctl reload dealhunter > /dev/null 2>&1 || true
    endscript
}
EOF

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Edit /etc/systemd/system/dealhunter.service and set your email credentials:"
echo "   Environment=DEALHUNTER_EMAIL_USER=your_email@gmail.com"
echo "   Environment=DEALHUNTER_EMAIL_PASS=your_app_password"
echo "   Environment=DEALHUNTER_EMAIL_TO=destination@gmail.com"
echo ""
echo "2. Create filters.yaml with your rules:"
echo "   cp $DEALHUNTER_DIR/config/filters.yaml.example $DEALHUNTER_DIR/config/filters.yaml"
echo "   # Edit $DEALHUNTER_DIR/config/filters.yaml"
echo ""
echo "3. Start the service:"
echo "   systemctl start dealhunter"
echo ""
echo "4. Check status:"
echo "   systemctl status dealhunter"
echo "   journalctl -u dealhunter -f"