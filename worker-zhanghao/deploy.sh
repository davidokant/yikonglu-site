#!/bin/bash
# 部署账号 Worker。用法：bash deploy.sh [test]
# test：部署成 yikonglu-zhanghao-test，只开 workers.dev（测试完删掉）；不带参数：正式 yikonglu-zhanghao，挂 yikonglu.com/api/zh/* 两条路由＋每天清理定时。
set -e
cd "$(dirname "$0")"
CF=https://api.cloudflare.com/client/v4; A=e32d63cebf9d92aacf246c70d3d6e05c; Z=6c0048349704375ef77e98812afbf5b9
DB=c618af9f-40ba-4817-9817-fc6ffff2636b
N=yikonglu-zhanghao; [ "$1" = test ] && N=yikonglu-zhanghao-test
EX=""; [ "$1" = test ] && EX=',{"type":"plain_text","name":"EXTRA_ORIGIN","text":"https://yikonglu-zhanghao-test.yikonglu.workers.dev"}'
# 有就保留旧 PEPPER；第一次部署时生成
HAS=$(curl -s $CF/accounts/$A/workers/scripts/$N/secrets -H "Authorization: Bearer x" | python3 -c "import sys,json;d=json.load(sys.stdin);print(any(x['name']=='PEPPER' for x in (d.get('result') or [])))" 2>/dev/null || echo False)
if [ "$HAS" = True ]; then PB=''; KEEP='"keep_bindings":["secret_text"],'; else PB=',{"type":"secret_text","name":"PEPPER","text":"'$(python3 -c "import secrets;print(secrets.token_hex(24))")'"}'; KEEP=''; fi
M=$(mktemp); echo '{'$KEEP'"main_module":"index.js","compatibility_date":"2025-09-01","bindings":[{"type":"d1","name":"DB","id":"'$DB'"},{"type":"send_email","name":"EMAIL"}'$PB$EX']}' > $M
curl -s -X PUT $CF/accounts/$A/workers/scripts/$N -H "Authorization: Bearer x" -F metadata=@$M -F "index.js=@index.js;type=application/javascript+module" | python3 -c "import sys,json;d=json.load(sys.stdin);print('部署', d['success'], d.get('errors'))"
rm -f $M
if [ "$1" = test ]; then
  curl -s -X POST $CF/accounts/$A/workers/scripts/$N/subdomain -H "Authorization: Bearer x" -H "Content-Type: application/json" --data '{"enabled":true}' >/dev/null; echo "测试地址 https://$N.yikonglu.workers.dev/"
else
  curl -s -X PUT $CF/accounts/$A/workers/scripts/$N/schedules -H "Authorization: Bearer x" -H "Content-Type: application/json" --data '[{"cron":"23 18 * * *"}]' | head -c 120; echo
  EXR=$(curl -s "$CF/zones/$Z/workers/routes" -H "Authorization: Bearer x")
  for p in "yikonglu.com/api/zh/*" "www.yikonglu.com/api/zh/*"; do
    echo "$EXR" | grep -q "\"$p\"" && continue
    curl -s -X POST "$CF/zones/$Z/workers/routes" -H "Authorization: Bearer x" -H "Content-Type: application/json" --data "{\"pattern\":\"$p\",\"script\":\"$N\"}" | head -c 160; echo
  done
fi
