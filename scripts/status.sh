#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
sudo docker compose ps
sudo docker inspect picoclaw-itmo --format 'User={{.Config.User}} Restart={{.HostConfig.RestartPolicy.Name}} ReadOnlyRoot={{.HostConfig.ReadonlyRootfs}} Image={{.Image}}'
sudo docker compose exec -T agent picoclaw cron list
printf '\n--- Модель ---\n'; cat data/model-info.json
printf '\n--- Реальные измерения ---\n'
if [[ -f data/workspace/monitor-results.jsonl ]]; then tail -n 20 data/workspace/monitor-results.jsonl; else echo 'Измерений еще нет.'; fi
