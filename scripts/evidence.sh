#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
out="evidence/$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$out"
{ date -Is; hostname; uname -a; nproc; free -h; df -h /; docker --version; sudo docker compose version; } > "$out/server.txt"
sudo docker compose ps > "$out/containers.txt"
sudo docker inspect picoclaw-itmo --format 'User={{.Config.User}} Restart={{.HostConfig.RestartPolicy.Name}} ReadOnlyRoot={{.HostConfig.ReadonlyRootfs}} Image={{.Image}}' > "$out/isolation.txt"
sudo nft list table inet pico_itmo_guard >> "$out/isolation.txt"
sudo docker compose exec -T agent picoclaw cron list > "$out/cron.txt" 2>&1 || true
cp compose.yaml data/model-info.json "$out/"
[[ ! -f data/workspace/monitor-results.jsonl ]] || cp data/workspace/monitor-results.jsonl "$out/"
# Do not export raw container logs or configuration automatically: they may contain secrets.
echo "Сохранены измерения и безопасные сведения: $out. Логи проверь вручную перед публикацией."
