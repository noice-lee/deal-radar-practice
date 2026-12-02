#!/bin/bash
# deal-radar 固定启动脚本：每次原样调用，避免命令文本漂移导致重复审批
cd "$(dirname "$0")" || exit 1
if curl -s -m 3 localhost:3000/healthz >/dev/null 2>&1; then
  echo ALREADY_RUNNING
  exit 0
fi
PORT=3000 nohup bun run start > /tmp/dealradar.log 2>&1 &
for i in $(seq 1 15); do
  sleep 2
  if curl -s -m 3 localhost:3000/healthz >/dev/null 2>&1; then
    echo STARTED
    exit 0
  fi
done
echo FAILED
tail -5 /tmp/dealradar.log
