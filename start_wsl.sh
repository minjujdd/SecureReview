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
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
echo "SecureReview v13 주소: http://127.0.0.1:$port  (Windows 브라우저에서도 열림)"
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "$port"
