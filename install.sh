#!/usr/bin/env bash
# Run from the project folder as your normal user: bash install.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

python3 -m venv "$DIR/venv"
"$DIR/venv/bin/pip" install -r "$DIR/requirements.txt"

sudo tee /etc/systemd/system/ai-crud.service > /dev/null <<UNIT
[Unit]
Description=Local AI CRUD API
After=network.target ollama.service
Wants=ollama.service

[Service]
User=$(whoami)
WorkingDirectory=$DIR
ExecStart="$DIR/venv/bin/uvicorn" main:app --host 127.0.0.1 --port 8000
Environment=OLLAMA_MODEL=llama3.2:1b
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

sudo systemctl daemon-reload
sudo systemctl enable ai-crud
sudo systemctl restart ai-crud
systemctl status ai-crud --no-pager
