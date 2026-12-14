#!/usr/bin/env python3
"""Dev launcher: re-runs inside ./.venv if present (for faster-whisper), then starts the MCP server.
Installed users run `claude-live-cam-mcp` or `uvx claude-live-cam` instead."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
_VPY = os.path.join(HERE, ".venv", "bin", "python")
if os.path.exists(_VPY) and os.path.realpath(sys.prefix) != os.path.realpath(os.path.join(HERE, ".venv")) and not os.environ.get("CLC_NOVENV"):
    os.execv(_VPY, [_VPY] + sys.argv)
sys.path.insert(0, HERE)
from claude_live_cam.server import main
if __name__ == "__main__":
    main()
