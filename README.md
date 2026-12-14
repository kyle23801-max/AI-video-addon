# Claude Live Cam

Talk to Claude while it looks through your camera or at your screen. The standalone app sends a few still frames with each question so Claude can compare what changed.

## Choose how to run it

| What you want | Start here |
| --- | --- |
| Camera preview, typed or spoken questions, and spoken replies | [Standalone app in Chrome or Edge, plus Electron on macOS](INSTALL.md#standalone-app) |
| Camera, screen, microphone, and speaker tools inside your AI client | [Connect an MCP client](INSTALL.md#connect-an-mcp-client) |
| An isolated command or a Python installation | [uvx, pip, or pipx](INSTALL.md#install-with-uvx-or-pip) · [Release wheel](INSTALL.md#install-a-release-wheel) |

The standalone app uses a signed-in Claude Code CLI by default and can use the Anthropic API instead. It keeps a rolling frame history in the browser, with a default of 60 seconds, and sends up to three frames per question by default. Open the app, allow camera access, and type a question or say “Hey Claude” followed by your question. Hold Space or the mic button to speak without the wake word. Press Esc or Stop to interrupt a reply.

The MCP server runs on the computer with the camera. Your client launches it over standard input/output (stdio) and calls its tools when asked. MCP voice input records on demand. Use `watch_start` to start background frame capture. The server needs Python 3.9+ and FFmpeg for camera, screen, and microphone capture. Install the optional faster-whisper package for microphone transcription. The MCP server itself needs no Anthropic API key.

See [ChatGPT setup](INSTALL.md#chatgpt) for local desktop configuration and hosted web requirements. See [release builds](INSTALL.md#build-release-artifacts) for the wheel and Claude Desktop bundle.

## MCP tool reference

| Tool | Arguments | What it does |
| --- | --- | --- |
| `look_camera` | `count` (1–6, default 1), `interval_seconds` (default 1) | Returns live JPEG frames, pausing for `interval_seconds` between captures. |
| `look_screen` | None | Returns a screenshot. The captured display area depends on the operating system and capture tool. |
| `watch_start` | `source` (`camera` or `screen`, default `camera`), `interval_seconds` (default 2, minimum 1), `keep_frames` (1–120, default 30) | Starts a rolling buffer for the chosen source. The interval is the wait between capture attempts. |
| `recent_frames` | `count` (1–8, default 3) | Returns evenly spaced buffered JPEGs, oldest to newest, with their ages. A count of 1 returns the newest frame. |
| `watch_stop` | None | Stops background capture and clears the rolling buffer. Quit the client to terminate its server process. |
| `listen` | `seconds` (1–60, default 6) | Records a microphone clip and returns an English transcript using local faster-whisper. The first run may download model weights. |
| `speak` | `text` (required, up to 2,000 characters used), `voice` (optional) | Starts playback using a system speech engine. |
| `list_devices` | None | Lists available camera and microphone devices. Start here when checking a new client connection. |

## Privacy

Capture and rolling buffers live on your computer. Both the standalone app and the MCP server may briefly write local temporary media files during capture or a CLI request. The standalone app sends selected frames, your prompt, and conversation context to Anthropic through the backend you choose. The MCP server returns requested images or transcripts to your client, which may forward or retain them according to the client and provider's settings. Screen capture can include private windows or other displays, depending on your platform.

The standalone API backend reads `ANTHROPIC_API_KEY` from the local Python server's environment. Keep the key out of browser code, MCP client settings, and the repository. Chrome's built-in speech recognition can send audio to its speech service. For on-device transcription in the standalone app, use the Electron wrapper with faster-whisper. The MCP `listen` tool transcribes locally.

## Verification

Local verification covers the MCP stdio handshake, mocked platform tests, macOS camera and screen capture, local pip, uvx, and pipx installs, and the browser UI with simulated media. See [verification status](INSTALL.md#verification-status) for the limits of those checks and [troubleshooting](TROUBLESHOOTING.md) for device or setup issues.

[MIT License](LICENSE)
