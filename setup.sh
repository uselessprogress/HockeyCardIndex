#!/usr/bin/env bash
set -e

echo "=== HockeyCardIndex Setup ==="

# System dependencies
echo "[1/4] Installing system packages..."
sudo apt-get install -y python3-tk python3-venv python3-dev

# Virtual environment
echo "[2/4] Creating virtual environment..."
python3 -m venv venv

# Python packages
echo "[3/4] Installing Python packages..."
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt

# Captures directory
echo "[4/4] Creating captures directory..."
mkdir -p captures

echo ""
echo "=== Setup complete ==="
echo ""
echo "To run the app:"
echo "  venv/bin/python app.py"
echo ""
echo "To enable Claude Vision auto-extraction, set your Anthropic API key:"
echo "  Option 1 — environment variable (current session):"
echo "    export ANTHROPIC_API_KEY='sk-ant-...'"
echo ""
echo "  Option 2 — .env file (persistent):"
echo "    echo \"ANTHROPIC_API_KEY=sk-ant-...\" > .env"
echo ""
echo "The app works without an API key — you'll just fill in card details manually."
