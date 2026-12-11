#!/bin/bash
# Fresh demo environment (fictional accounts/documents) in data/demo, server on 127.0.0.1:8012 (background).
cd "$(dirname "$0")/../.."
PY=${PY:-$HOME/srvenv/bin/python}
export SECUREREVIEW_DATA=$PWD/data/demo SECUREREVIEW_DEMO=1
pkill -f "uvicorn app:app" 2>/dev/null; sleep 1
[ "${KEEP:-0}" = "1" ] || rm -rf "$SECUREREVIEW_DATA"
"$PY" manage.py seed-demo --with-documents
nohup "$PY" -m uvicorn app:app --host 127.0.0.1 --port 8012 > /tmp/sr_demo.log 2>&1 &
sleep 3; curl -s -o /dev/null -w "server %{http_code}\n" http://127.0.0.1:8012/login
