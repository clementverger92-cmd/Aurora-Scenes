#!/usr/bin/env bash
# Installation d'Aurora Scènes sur un Raspberry Pi (Raspberry Pi OS avec bureau).
# Usage : cd ~/Aurora-Scenes && bash install.sh   (ne pas lancer avec sudo)
set -e
if [ "$EUID" -eq 0 ]; then echo "Lance ce script sans sudo."; exit 1; fi
DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(whoami)"

echo "→ Installation des paquets…"
sudo apt update
sudo apt install -y python3-flask mpv git
sudo apt install -y chromium || sudo apt install -y chromium-browser

echo "→ Connexion automatique au bureau (nécessaire pour la projection)…"
sudo raspi-config nonint do_boot_behaviour B4

echo "→ Installation du service au démarrage…"
sed -e "s|^User=.*|User=$USER_NAME|" -e "s|^WorkingDirectory=.*|WorkingDirectory=$DIR|" \
    "$DIR/aurora.service" | sudo tee /etc/systemd/system/aurora.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now aurora

echo "Terminé. Ouvre http://$(hostname -I | awk '{print $1}'):8080"
echo "Redémarre le Raspberry (sudo reboot) pour activer la connexion automatique au bureau."
