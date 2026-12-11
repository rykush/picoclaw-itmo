# Демонстрация

Из корня проекта на уже работающем сервере:

```sh
sudo docker compose ps
sudo docker stats --no-stream picoclaw-itmo
sudo systemctl is-active pico-itmo-guard
sudo docker inspect picoclaw-itmo --format 'User={{.Config.User}} Restart={{.HostConfig.RestartPolicy.Name}} ReadOnlyRoot={{.HostConfig.ReadonlyRootfs}}'
cat workspace/skills/site-monitor/SKILL.md
cat workspace/skills/site-monitor/check.sh
```

В Telegram запросите тему исследования из памяти или один вызов навыка site-monitor. Запрос к боту расходует токены. Не показывайте конфигурацию или историю переписки целиком.

Одна проверка непосредственно, без LLM:

```sh
sudo docker compose exec -T agent sh skills/site-monitor/check.sh
```

Один автоматический запуск через systemd (не включает периодический LLM cron):

```sh
unit="pico-monitor-demo-$(date +%s)"
sudo systemd-run --unit="$unit" --on-active=30s --timer-property=AccuracySec=1s --working-directory="$PWD" /usr/bin/docker compose exec -T agent sh skills/site-monitor/check.sh
systemctl list-timers --all | grep pico-monitor
```

После срабатывания: `sudo journalctl -u "$unit.service" --no-pager`. Сохранённые шесть измерений доступны в docs/results/monitoring.csv. Не перезагружайте рабочую VM ради записи. Не включайте встроенный LLM cron без подтверждённого контроля расходов.

Офлайн-проверка исходников: `python3 scripts/test_local.py`. Тесты имитируют ответы, не обращаются к реальному сайту или API.
