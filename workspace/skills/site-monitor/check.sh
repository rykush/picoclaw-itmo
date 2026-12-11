#!/bin/sh
set -eu
cd /data/workspace 2>/dev/null || cd "$(dirname "$0")/../.."
url='https://research.mykonstruktiv.ru/'
stamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)
# Only measure the response; never interpret page contents.
rc=0
metrics=$(curl --silent --show-error --connect-timeout 8 --max-time 15 \
  --proto '=https' --output /dev/null --write-out '%{http_code} %{time_total} %{size_download}' \
  --user-agent 'ITMO-PicoClaw-Lab/1.0' "$url" 2>/dev/null) || rc=$?
set -- $metrics
code=${1:-000}; seconds=${2:-0}; size=${3:-0}
case "$code" in [0-9][0-9][0-9]) ;; *) code=000;; esac
# The exit status has precedence over the HTTP status (e.g., a truncated transfer).
if [ "$rc" -ne 0 ]; then status=NETWORK_ERROR
elif [ "$code" = 429 ]; then status=RATE_LIMIT
elif [ "$code" -ge 200 ] && [ "$code" -lt 300 ]; then
  if [ "$size" = 0 ]; then status=EMPTY
  elif awk -v t="$seconds" 'BEGIN {exit !(t > 2)}'; then status=SLOW
  else status=UP; fi
else status=HTTP_ERROR; fi
line=$(printf '{"timestamp":"%s","url":"%s","http_code":"%s","seconds":%s,"bytes":%s,"curl_exit":%s,"status":"%s"}' \
 "$stamp" "$url" "$code" "$seconds" "$size" "$rc" "$status")
printf '%s\n' "$line" >> monitor-results.jsonl
printf '%s\n' "$line"
