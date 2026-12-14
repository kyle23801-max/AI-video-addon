#!/bin/bash
# Usage: ./run.sh            (uses the Claude CLI logged in on this computer)
#        ./run.sh --backend api   (needs ANTHROPIC_API_KEY, or put it in ~/.claude-live-cam.env)
cd "$(dirname "$0")"
[ -f ~/.claude-live-cam.env ] && set -a && . ~/.claude-live-cam.env && set +a
(sleep 1; open "http://localhost:8765") &
exec python3 server.py "$@"
