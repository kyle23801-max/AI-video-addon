# Live test: ChatGPT desktop app and Google Antigravity

About 10 minutes each. Neither client has been tested with Claude Live Cam yet; this checklist is how to find out. Run both on the computer with the camera.

Prerequisite: `uvx` works in a terminal (`uvx --version`). If not, install [uv](https://docs.astral.sh/uv/). On macOS, allow camera access for the app when prompted.

## ChatGPT desktop app

1. Open **Settings → MCP servers → Add server**.
2. Name: `claude-live-cam`. Type: **STDIO**.
3. Command: `uvx`. Arguments, one per line or as the form allows:
   `--from`, `git+https://github.com/kyle23801-max/AI-video-addon.git`, `claude-live-cam-mcp`
4. Save, then press **Restart**.
5. In a local session, type `/mcp`. Expected: `claude-live-cam` listed.
6. Ask: "Call list_devices." Then use the /live prompt (or say "start live mode"), answer "camera", and ask: "what do you see?" It should call `look` by itself.
7. Alternative to the form: add this to `~/.codex/config.toml` (shared with the Codex CLI) and restart:

```toml
[mcp_servers.claude-live-cam]
command = "uvx"
args = ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
startup_timeout_sec = 60
tool_timeout_sec = 120
```

If the server is missing, use the absolute path to `uvx` (`which uvx`, or `where uvx` on Windows) as the command.

## Google Antigravity

1. Click **...** at the top of the agent side panel → **MCP Servers → Manage MCP Servers → View raw config**.
2. Add (merge into any existing `mcpServers`) and save:

```json
{
  "mcpServers": {
    "claude-live-cam": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"],
      "timeoutSeconds": 120
    }
  }
}
```

3. Reopen **Manage MCP Servers**. Expected: `claude-live-cam` shown with its 5 tools (start_live, look, history, stop_live, list_devices).
4. In the agent chat ask: "Call list_devices." Then use the /live prompt (or say "start live mode"), answer "camera", and ask: "what do you see?" It should call `look` by itself.
5. Move something in view and ask again WITHOUT saying "look": did it call `look` on its own and notice? Say "stop": did it call `stop_live`? (Voice tools are off by default; use dictation.)

## What to report back

- Did the server appear and list tools? Did `look` return a real image of your room?
- Did it look on its own each turn, or only when told? (This is the key question for the one-step start.)
- Any error text or timeout. Open an issue on the repo with it.

## Not verified

Both setups follow each vendor's current docs (checked 2026-12-15) but have not run in the real apps. Tool images may display differently or not at all in a client that does not render MCP image results; if so, the text reply will still show whether the call succeeded.
