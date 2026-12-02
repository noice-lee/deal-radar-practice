#!/bin/bash
# deal-radar 刷新驱动（沙箱抓取版，2026-11-25 起）：
# 1) 经 E2B 沙箱直连抓取全部六个源，更新本机镜像 mirror/<key>.rss（失败的源保留旧镜像）
# 2) 起本机镜像服务 127.0.0.1:8797（仅本机可读，脚本退出即关）
# 3) 确保 deal-radar 服务在跑（固定启动脚本 start-local.sh）
# 4) 触发 refreshDeals，最后打印各源状态与 LINUX DO 入库数
# 每次原样调用，避免命令文本漂移导致重复审批。
set -u
cd "$(dirname "$0")" || exit 1

tools/.venv/bin/python tools/fetch_all_via_e2b.py || echo "SANDBOX_FETCH_FAILED_KEEP_OLD_MIRROR"

python3 -m http.server 8797 --bind 127.0.0.1 --directory mirror >/tmp/dealradar-mirror.log 2>&1 &
MPID=$!
trap 'kill $MPID 2>/dev/null' EXIT
sleep 1

bash start-local.sh

curl -s -m 900 -X POST localhost:3000/actions -H 'Content-Type: application/json' -d '{"action":"refreshDeals"}' >/tmp/dealradar-refresh.json
echo "REFRESH_DONE response_bytes=$(stat -c%s /tmp/dealradar-refresh.json 2>/dev/null || echo 0)"

python3 - <<'EOF'
import sqlite3
db = sqlite3.connect("data/deals.sqlite")
db.row_factory = sqlite3.Row
print("-- source_status --")
for row in db.execute("SELECT * FROM source_status ORDER BY source"):
    print(dict(row))
print("-- deals by source --")
for row in db.execute("SELECT source, COUNT(*) AS n FROM deals GROUP BY source ORDER BY source"):
    print(dict(row))
EOF
