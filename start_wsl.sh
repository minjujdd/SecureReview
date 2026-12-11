#!/bin/bash
# Windows(WSL Ubuntu)·Linux 실행 스크립트. Windows 원본 환경에서는 검사 프로세스 격리(seccomp)를
# 쓸 수 없어 서버가 검사를 거부하므로 WSL에서 실행한다.
# 준비(최초 1회, Ubuntu): sudo apt install tesseract-ocr tesseract-ocr-kor python3-venv libseccomp2
#   Ollama: https://ollama.com/download 설치 후 `ollama pull qwen2.5:3b`
set -eu
cd "$(dirname "$0")"
port=${PORT:-8012}
if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
  OLLAMA_HOST=127.0.0.1:11434 nohup ollama serve >/tmp/ollama.log 2>&1 &
  sleep 3
fi
PY=${PY:-.venv/bin/python}
if [ "$PY" = ".venv/bin/python" ]; then
  [ -x .venv/bin/python ] || python3 -m venv .venv
  .venv/bin/python -m pip install -q -r requirements.txt
fi
"$PY" manage.py init-db
# 데모 계정·문서(가상)는 데모 환경에서만: SECUREREVIEW_DEMO=1 ./start_wsl.sh
if [ "${SECUREREVIEW_DEMO:-0}" = "1" ]; then "$PY" manage.py seed-demo --with-documents; fi
echo "SecureReview v14 주소: http://127.0.0.1:$port  (Windows 브라우저에서도 열림)"
exec "$PY" -m uvicorn app:app --host 127.0.0.1 --port "$port"
