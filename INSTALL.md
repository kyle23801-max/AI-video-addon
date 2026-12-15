# Install Claude Live Cam

Use the standalone app for a camera preview and a voice conversation with Claude. Use the MCP server when you want your existing client to call camera, screen, microphone, or speaker tools. Both run on the machine that has the devices.

The local macOS tests cover the wheel and unpacked bundle. GitHub installs, live MCP client sessions, and Windows/Linux hardware checks are still pending. See [verification status](#verification-status).

## Prerequisites

- **MCP server and browser app** — Python 3.9 or newer. On Windows, use `py -3` for terminal examples written with `python3`, or use `python` if it points to the right interpreter. For JSON and TOML commands, use the actual interpreter executable path when needed.
- **MCP capture** — FFmpeg on the client process's PATH. Check with `ffmpeg -version`. On macOS, Homebrew users can run `brew install ffmpeg`. On Windows, install a [Windows FFmpeg build](https://ffmpeg.org/download.html) and add its `bin` directory to PATH. On Debian or Ubuntu, run `sudo apt install ffmpeg`. The standalone browser app gets camera and screen frames from the browser and does not require FFmpeg for those features.
- **Git** — Install Git for `git clone` and the `git+` install commands. You can use a downloaded source ZIP or release artifact with a local install command.
- **Source checkout** — For the standalone app, a local package install, or building a bundle, clone the repository or unpack its GitHub source ZIP once the source is available. If you already have the source, start in that directory.

```sh
git clone https://github.com/kyle23801-max/AI-video-addon.git
cd AI-video-addon
```

## Install with uvx or pip

These commands install or run the **MCP server**. Use the source checkout for the standalone app.

### uvx

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, check the local checkout from its root.

```sh
uvx --from . claude-live-cam-mcp --version
```

When the repository is accessible and contains the package, run directly from GitHub. This command can also launch the MCP server if you omit `--version`.

```sh
uvx --from git+https://github.com/kyle23801-max/AI-video-addon.git claude-live-cam-mcp --version
```

The first launch needs access to the package source and build dependencies. For the local checkout with transcription available, use `uvx --from ".[stt]" claude-live-cam-mcp` from the repository root. [uv tool documentation](https://docs.astral.sh/uv/guides/tools/)

### pip

From the repository root, use a virtual environment so the install stays separate from your system Python. For microphone transcription, use `".[stt]"` in place of `.` on the install line.

**macOS or Linux**

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install .
./.venv/bin/python -m claude_live_cam --version
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m claude_live_cam --version
```

To install from GitHub when the source is available, use the same virtual environment interpreter and replace the install argument `.` with `"git+https://github.com/kyle23801-max/AI-video-addon.git"`. Git must be installed. The installed `claude-live-cam-mcp` command also works from the environment's `bin` or `Scripts` directory. [pip Git install documentation](https://pip.pypa.io/en/stable/topics/vcs-support/)

### Install a release wheel

Download `claude_live_cam-1.2.0-py3-none-any.whl` from the [release assets](https://github.com/kyle23801-max/AI-video-addon/releases) when available, or build it locally using the instructions below. Create a virtual environment as in the pip section and run its Python executable with the downloaded wheel's path.

```sh
python -m pip install "/path/to/claude_live_cam-1.2.0-py3-none-any.whl"
python -m claude_live_cam --version
```

Use the virtual environment's `bin/python` on macOS or Linux or `Scripts\python.exe` on Windows in place of `python` if the environment is inactive.

### pipx

With [pipx](https://pipx.pypa.io/stable/) installed, run the MCP server from the source checkout without installing into your project environment.

```sh
pipx run --spec . claude-live-cam-mcp --version
```

### Enable MCP microphone transcription

Voice is off by default. To use our own `listen`/`speak` tools instead of your client's voice, set `CLC_VOICE=1` in the server's environment, and for `listen` choose the instructions for your install method. For a client launched with uvx, use the same `--from` value in its server arguments and omit `--version`.

```sh
# uvx from a local checkout
uvx --from ".[stt]" claude-live-cam-mcp --version

# uvx or pip from GitHub after the source is published
uvx --from "claude-live-cam[stt] @ git+https://github.com/kyle23801-max/AI-video-addon.git" claude-live-cam-mcp --version
python -m pip install "claude-live-cam[stt] @ git+https://github.com/kyle23801-max/AI-video-addon.git"

# pip from a local checkout or wheel (use your MCP environment's Python)
python -m pip install ".[stt]"
python -m pip install "/path/to/claude_live_cam-1.2.0-py3-none-any.whl[stt]"

# pipx from a local checkout
pipx run --spec ".[stt]" claude-live-cam-mcp --version
```

For the Desktop extension, install `faster-whisper` into the Python interpreter the bundle launches. The manual JSON option can point to a virtual environment where you installed the extra. The first transcription can take longer while the model downloads.

## Connect an MCP client

[Claude Desktop](#claude-desktop) · [Claude Code](#claude-code) · [Antigravity](#google-antigravity) · [Antigravity CLI (agy)](#antigravity-cli-agy) · [Gemini CLI (legacy)](#gemini-cli-legacy) · [Codex CLI](#codex-cli) · [ChatGPT](#chatgpt) · [Cursor](#cursor) · [VS Code](#vs-code)

The examples use `uvx` and the GitHub source URL. The GitHub commands require published source and access to the repository. With an existing local checkout, replace the Git URL after `--from` with its **absolute path**, such as `/home/alex/AI-video-addon` or `C:/Users/Alex/AI-video-addon`. For a [pip install](#pip), replace `command` with the absolute path to the virtual environment's Python executable and set `args` to `["-m", "claude_live_cam"]`. To run the checkout without installing a package, use your Python executable as `command` and the absolute path to `mcp_server.py` as the only argument. Use an absolute path to `uvx` if a desktop client cannot find it. On Windows, use forward slashes in JSON or escape each backslash as `\\`.

Merge the new server entry into an existing settings file so other servers and settings are preserved. Run the client locally on the computer with the camera. Cursor and VS Code are code editors (IDEs) with built-in AI chat that can load MCP servers; you do not need to write code to use them with Claude Live Cam. The configurations link to the relevant client documentation. Live tool calls in these named clients remain unverified. Once connected, ask it to call `list_devices`, then use the `/live` prompt (or say "start live mode") and answer camera or screen. Try it on a scene you're comfortable sharing.

### Claude Desktop

**Option A — Desktop extension (.mcpb)**

If a release lists `claude-live-cam.mcpb` under Assets, use that file. For a source build on macOS, Windows, or Linux, follow [the release build instructions](#build-release-artifacts). The manual JSON setup below works from a checkout without building a bundle. [GitHub Releases](https://github.com/kyle23801-max/AI-video-addon/releases)

In Claude Desktop, open **Settings → Desktop app → Manage** next to Extensions. Under **Advanced settings**, choose **Install Extension…** and select `dist/claude-live-cam.mcpb` or your downloaded bundle. In older layouts, start at **Settings → Extensions**. The bundle uses `python3` on macOS and Linux and `python` on Windows, plus FFmpeg for capture. If your installation only exposes Python through `py`, use the JSON option with the actual interpreter path. For optional transcription, the interpreter that launches the bundle needs faster-whisper. Custom extensions can be restricted by organization policy. [Claude Desktop extension docs](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)

**Option B — Manual JSON**

Open **Settings → Developer → Edit Config**. The usual file locations are listed below. Use the app's **Edit Config** command to confirm the location on your machine. [MCP local setup guide](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

| OS | File |
| --- | --- |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` ([Claude Desktop beta](https://support.claude.com/en/articles/10065433-install-claude-desktop)) |

```json
{
  "mcpServers": {
    "claude-live-cam": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
    }
  }
}
```

Fully quit and reopen Claude Desktop, then check **Connectors** from the chat composer. Choose one installation option to avoid duplicate tools. This project's bundle import and client tool calls still need a live Claude Desktop test.

### Claude Code

Run this in your normal terminal. Use `--scope user` to make the server available across projects.

```sh
claude mcp add --transport stdio --scope user claude-live-cam -- uvx --from git+https://github.com/kyle23801-max/AI-video-addon.git claude-live-cam-mcp
claude mcp list
```

In a Claude Code session, run `/mcp` to check status. For a source checkout, put your Python executable and absolute script path after the `--` separator. [Claude Code MCP docs](https://code.claude.com/docs/en/mcp#option-3-add-a-local-stdio-server)

### Google Antigravity

Antigravity is Google's agent-first IDE (a code editor with built-in AI). It is the IDE; the terminal tool is the Antigravity CLI below. Its MCP config is separate from the old Gemini CLI `settings.json`. In the IDE, click **...** at the top of the agent side panel, choose **MCP Servers → Manage MCP Servers → View raw config**, and add this entry. The file is `~/.gemini/config/mcp_config.json` globally, or `<workspace>/.agents/mcp_config.json` for one workspace.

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

The first launch downloads the package, so a long first start is normal. The CLI form is `agy mcp add claude-live-cam -- uvx --from git+https://github.com/kyle23801-max/AI-video-addon.git claude-live-cam-mcp`. Merge the entry into the existing file instead of replacing it. A live Antigravity session with this project is unverified. [Antigravity MCP docs](https://antigravity.google/docs/mcp)

The consumer Gemini app (web or phone) cannot start a local program on your computer, and no local MCP setup for it was found in Google's docs. Use Antigravity or the Antigravity CLI for Gemini.

### Antigravity CLI (agy)

Google replaced Gemini CLI with the Antigravity CLI, command `agy`. Google's announcement (19 May 2026) says Gemini CLI stopped serving Google AI Pro, Ultra and free "Code Assist for individuals" users on 18 June 2026. Install `agy` per [Google's install page](https://antigravity.google/docs/install?tab=cli) (`curl -fsSL https://antigravity.google/cli/install.sh | bash` on macOS/Linux, `irm https://antigravity.google/cli/install.ps1 | iex` in Windows PowerShell), then `agy login`. [Announcement](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/)

```sh
agy mcp add claude-live-cam -- uvx --from git+https://github.com/kyle23801-max/AI-video-addon.git claude-live-cam-mcp
agy mcp list
```

Or put the same JSON entry shown under Antigravity above into `~/.gemini/config/mcp_config.json` (all projects) or `<workspace>/.agents/mcp_config.json`. If you already had MCP servers in Gemini CLI's `settings.json`, `agy plugin import gemini` migrates them. Inside `agy`, `/mcp` manages servers.

Images: Google's docs describe attaching images in the `agy` terminal UI by pasting (Ctrl+V). They do not document image input for the non-interactive `-p` mode. Whether `agy` can view the images this server returns from `look` is therefore unverified, and the standalone app has no Antigravity backend for that reason. `agy` is not installed on the development machine, so none of this was run. [Antigravity MCP docs](https://antigravity.google/docs/mcp) · [migration guide](https://antigravity.google/docs/cli/gcli-migration)

### Gemini CLI (legacy)

Gemini CLI is being retired. Per Google, it still works only for users on a paid Gemini or Gemini Enterprise Agent Platform API key, or on a Gemini Code Assist Standard or Enterprise license. Everyone else should use the [Antigravity CLI](#antigravity-cli-agy). If you are in the first group, add this to `~/.gemini/settings.json` (user) or `.gemini/settings.json` (workspace). This entry format was not re-checked against current Gemini CLI documentation and has not been run.

```json
{
  "mcpServers": {
    "claude-live-cam": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
    }
  }
}
```

Check with `gemini mcp list` or `/mcp`. [Gemini CLI MCP docs](https://geminicli.com/docs/tools/mcp-server/)

### Codex CLI

The Codex CLI is also a backend for the standalone app, see [Use Codex in the app](#use-codex-in-the-standalone-app). Its documented `--image` flag also works with `codex exec`.

Add this to `~/.codex/config.toml` or to `.codex/config.toml` in a trusted project.

```toml
[mcp_servers.claude-live-cam]
command = "uvx"
args = ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
startup_timeout_sec = 60
tool_timeout_sec = 120
```

Check with `codex mcp list` or `/mcp` in a Codex session. [OpenAI MCP docs](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

#### Use Codex in the standalone app

With the Codex CLI installed and signed in (`codex login`), run `python3 server.py --backend codex` (or set `CLC_BACKEND=codex`; `CODEX_MODEL` picks a model). Each question attaches the selected frames with `codex exec --image` in a read-only, throwaway session. Replies appear all at once instead of streaming, and take several seconds. Tested: a real Codex 0.175 call returned the correct colour for one and for two attached test images, and mocked unit tests cover the command and errors. Not tested: a live camera conversation through this backend, or Windows/Linux.

### ChatGPT

**Desktop with local MCP settings.** OpenAI documents this setup for local sessions in the desktop app. On the computer with the camera, open **Settings → MCP servers → Add server**, select **STDIO**, and enter the command and arguments from the Codex example above. You can also use the installed Python interpreter as the command with `-m claude_live_cam` as its arguments. Save and restart, then check `/mcp` in a local session. This setup shares the local Codex configuration. A live ChatGPT desktop session with this project is unverified. [ChatGPT desktop MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=app)

**Hosted web plugin.** ChatGPT's hosted plugin needs a reachable remote MCP endpoint over Streamable HTTP or HTTP/SSE. Claude Live Cam ships with local stdio. A hosted integration would need a bridge running alongside the camera process, with authentication and authorization for each capture tool. [OpenAI custom MCP server documentation](https://developers.openai.com/api/docs/guides/custom-mcp-server)

### Cursor

Add this to `~/.cursor/mcp.json` for your user or to `.cursor/mcp.json` for one project.

```json
{
  "mcpServers": {
    "claude-live-cam": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
    }
  }
}
```

In the local editor's MCP settings, check that the server is enabled and its tools are listed. [Cursor MCP docs](https://cursor.com/docs/context/mcp)

### VS Code

For the editor-managed MCP configuration, open **MCP: Open User Configuration** from the Command Palette, or use `.vscode/mcp.json` in a trusted workspace. Add the following entry under `servers`.

```json
{
  "servers": {
    "claude-live-cam": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"]
    }
  }
}
```

For the current **Copilot** session target, use **Chat: Open Customizations → MCP Servers → Add Server → Command (stdio)** with the same command and arguments, then choose **Global → Copilot Global** if available. For manual native configuration, use the following entry in Copilot's user `mcp-config.json`, or in workspace-root `.mcp.json` where supported. The portable format uses `mcpServers`.

```json
{
  "mcpServers": {
    "claude-live-cam": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kyle23801-max/AI-video-addon.git", "claude-live-cam-mcp"],
      "tools": ["*"]
    }
  }
}
```

Use a local session, review any trust prompt, and verify the chat shows a real `list_devices` tool call. [VS Code setup](https://code.visualstudio.com/docs/agent-customization/mcp-servers) · [Configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)

## Standalone app

### Chrome or Edge on macOS, Windows, and Linux

From the source root, run the local server and open <http://localhost:8765> in Chrome or Edge. Grant browser camera and microphone permissions as needed. To share a display or window, switch the source to **Screen** and choose it in the browser picker.

```sh
python3 server.py
```

On Windows PowerShell, use `py -3 server.py`. For the default backend, install [Claude Code](https://code.claude.com/docs/en/quickstart) and sign in on this computer. Confirm `claude --version` runs from the same terminal. To check the app without contacting Claude, run `python3 server.py --mock` (or `py -3 server.py --mock`), open the page, and send a typed question.

On macOS, `./run.sh` starts the server and opens a browser tab. To create a Finder launcher from a checkout you plan to keep in place, run `bash build_app.sh`. Open `~/Applications/Claude Live Cam.app`. It opens a dedicated Chrome or Edge window. In either browser, type a question or say “Hey Claude” followed by the question. Hold Space or the microphone button to speak without the wake word. Press Esc or Stop to interrupt a reply.

### Anthropic API backend

Set `ANTHROPIC_API_KEY` only in the environment of the local Python server, then run `python3 server.py --backend api` (Windows PowerShell: `py -3 server.py --backend api`). If your API account needs a different model, set `CLAUDE_MODEL` in that same environment. The macOS browser launchers can load a private `~/.claude-live-cam.env` outside the checkout. Set `CLC_BACKEND=api` there if you want the Finder launcher to use the API. The browser never needs the key.

### Electron on macOS

The Electron wrapper uses the same local Python server and defaults to on-device voice input. With Node.js and npm installed, run this from a source checkout on macOS. Close any other standalone instance first because Electron uses port 8765.

```sh
cd electron
npm ci
npm exec -- electron .
```

Electron inherits the launching terminal's environment. For offline voice, install faster-whisper in the source root's `.venv` so the server can select it automatically. The first run may need internet to download the model.

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install faster-whisper
```

For the optional macOS Finder package, move your checkout to `~/claude-live-cam` if you cloned it as `AI-video-addon`, create `~/Applications` if it is missing, and run `bash build_electron_app.sh` from the source root after `npm ci`. The application is created at `~/Applications/Claude Live Cam (Electron).app`. The Electron packaging script and its screen permission controls are macOS-specific. Electron on Windows and Linux is unverified. Use the browser entry point on those systems.

For offline transcription in a Windows browser session, create a venv, install faster-whisper into it, and start `server.py` using that venv's `Scripts\python.exe`. Chrome uses its built-in speech service when available and falls back to local transcription on a speech network error. Electron chooses local transcription by default.

## Build release artifacts

From the source root, use a separate build environment. The wheel is pure Python and works with Python 3.9 or newer. Use the source checkout to run the standalone app.

**macOS or Linux**

```sh
python3 -m venv .venv-build
./.venv-build/bin/python -m pip install build
./.venv-build/bin/python -m build --wheel
python3 packaging/mcpb/build.py
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install build
.\.venv-build\Scripts\python.exe -m build --wheel
py -3 packaging/mcpb/build.py
```

The build creates `dist/claude_live_cam-1.2.0-py3-none-any.whl` and `dist/claude-live-cam.mcpb`. Use the [wheel install](#install-a-release-wheel) or [Claude Desktop setup](#claude-desktop) to try them. The GitHub Actions packaging job builds the same artifacts and a source distribution once the workflow runs.

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for per-OS capture permissions, FFmpeg and Python on PATH, and the hardware self-test.

## Verification status

Client syntax was checked against the linked upstream documentation. On macOS, the local checkout ran with uvx and pipx. The wheel installed with pip on Python 3.9 and 3.12 and passed the stdio handshake. The unpacked bundle also initialized and listed all eight tools. The MCPB manifest passed schema validation. A macOS webcam capture and an MCP screenshot also succeeded. The GitHub-based installation and GitHub Actions matrix still need a run once the source is available. Full in-client sessions (including Antigravity), custom extension import, the ChatGPT desktop setup, and real Windows/Linux hardware are unverified. The standalone browser UI was tested headlessly with simulated media. Live browser speech recognition and a complete voice conversation through the model backend are unverified.
