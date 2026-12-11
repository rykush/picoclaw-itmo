#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [[ $(id -u) == 0 ]]; then echo 'Запускай от своего обычного пользователя, не root.'; exit 1; fi
sudo -v
for cmd in python3 docker curl; do command -v "$cmd" >/dev/null || { echo "Не установлено: $cmd"; exit 1; }; done
sudo docker compose version
if ! command -v nft >/dev/null; then sudo apt-get install -y nftables; fi
# Initial setup only. Do not overwrite an existing deployment or its credentials.
if [[ ! -f data/config.json ]]; then
  python3 scripts/configure.py
else
  echo 'Используется ранее созданная конфигурация. Для смены ключа сначала останови контейнер, затем python3 scripts/configure.py.'
fi
mkdir -p data/workspace/skills/site-monitor
chmod 700 data data/workspace
cp -rn workspace/. data/workspace/
# Fresh public checkouts have no personal memory or profile.
mkdir -p data/workspace/memory
[[ -e data/workspace/USER.md ]] || printf '# User\nOwner profile is not configured.\n' > data/workspace/USER.md
[[ -e data/workspace/memory/MEMORY.md ]] || printf '# Memory\nNo personal memory recorded.\n' > data/workspace/memory/MEMORY.md
# Keep source skill readable by the same non-root UID in the container.
chmod u+rx workspace/skills/site-monitor/check.sh
# Build the derivative image from the pinned base for a fresh installation.
if [[ ! -f .env ]]; then
  image=picoclaw-itmo:0.3.1-curl
  sudo docker build -f Dockerfile.monitor -t "$image" .
  printf 'PICO_IMAGE=%s\nPICO_UID=%s\nPICO_GID=%s\n' "$image" "$(id -u)" "$(id -g)" > .env
fi
# Establish the scoped firewall before starting the container; persist at boot.
sudo install -m 0644 scripts/network-guard.nft /etc/pico-itmo-guard.nft
sudo install -m 0644 scripts/pico-itmo-guard.service /etc/systemd/system/pico-itmo-guard.service
sudo systemctl daemon-reload
if ! sudo nft list table inet pico_itmo_guard >/dev/null 2>&1; then
  sudo systemctl enable --now pico-itmo-guard.service
else
  sudo systemctl enable pico-itmo-guard.service
fi
sudo nft list table inet pico_itmo_guard
sudo docker compose config --quiet
sudo docker compose run --rm --no-deps agent version
sudo docker compose up -d
sudo docker compose ps
printf '\nЗапущен контейнер. Для проверки: sudo docker compose logs --tail=80 agent\n'
