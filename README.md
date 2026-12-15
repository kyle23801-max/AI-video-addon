# Claude Live Cam

Talk to Claude while it looks through your camera or at your screen. The standalone app sends a few still frames with each question so Claude can compare what changed.

## Choose how to run it

| What you want | Start here |
| --- | --- |
| Camera preview, typed or spoken questions, and spoken replies | [Standalone app in Chrome or Edge, plus Electron on macOS](INSTALL.md#standalone-app) |
| Sight (camera or screen) added to the AI client you already use, no new app | [Connect an MCP client](INSTALL.md#connect-an-mcp-client) |
| An isolated command or a Python installation | [uvx, pip, or pipx](INSTALL.md#install-with-uvx-or-pip) · [Release wheel](INSTALL.md#install-a-release-wheel) |

The standalone app uses a signed-in Claude Code CLI by default and can use the Anthropic API or a signed-in OpenAI Codex CLI (`--backend codex`) instead. It keeps a rolling frame history in the browser, with a default of 60 seconds, and sends up to three frames per question by default. Open the app, allow camera access, and type a question or say “Hey Claude” followed by your question. Hold Space or the mic button to speak without the wake word. Press Esc or Stop to interrupt a reply.

**Which one?** The app is the main live experience: continuous camera preview, wake word, spoken replies, interruption. The MCP server is the lightweight option when you would rather not install an app: it adds sight to a client you already use. It is turn-based (see below) and cannot stream video.

The MCP server runs on the computer with the camera. Your client launches it over standard input/output (stdio). It needs Python 3.9+ and FFmpeg. No API key.

See [Antigravity setup](INSTALL.md#google-antigravity) (Gemini CLI has been replaced by the [Antigravity CLI](INSTALL.md#antigravity-cli-agy)), [Codex CLI](INSTALL.md#codex-cli), [ChatGPT setup](INSTALL.md#chatgpt) for local desktop configuration and hosted web requirements. See [release builds](INSTALL.md#build-release-artifacts) for the wheel and Claude Desktop bundle.

## Using the MCP: one step

1. Connect the server ([setup per client](INSTALL.md#connect-an-mcp-client)).
2. Start live mode with the **`/live`** prompt (clients that list MCP prompts), or just say **"start live mode"**.
3. Claude asks once: camera or screen? (default camera). The answer is remembered in `~/.claude-live-cam.json` (one word, `camera` or `screen`; set `CLC_CONFIG` to move it). You can say "switch to screen" later.
4. From then on Claude is told to call `look` at the start of every message you send, without being asked, and answer from the newest frame. Say "stop" and it calls `stop_live`.

Talk to it with **your client's own voice or dictation** (see below). The server only supplies sight.

### Tools (5 by default)

| Tool | What it does |
| --- | --- |
| `start_live` | Turns on live mode (`source` optional: `camera` or `screen`, otherwise remembered, otherwise Claude asks you). Starts a background capture thread (one frame every 3 s by default, up to 100 frames, about 5 minutes) and returns the first frame plus the rules. |
| `look` | Newest frame now, plus (in live mode) up to `context` (0-4, default 2) earlier frames from the buffer, roughly 10 s, 30 s, 90 s and 3 min old, labelled with their age. `count` 1-6 instead takes a few fresh frames about 1s apart. Works without live mode too (`source` optional). |
| `history` | Frames from the buffer, oldest to newest, with ages. `count` (1-8) evenly spaced; `from_seconds_ago` / `to_seconds_ago` pick a time window (e.g. 120 to 60 = the minute before last). |
| `stop_live` | Ends live mode, stops capture, discards frames. |
| `list_devices` | Lists cameras and mics. Set `CLC_CAMERA` / `CLC_MIC` to pick one. |

The older tools (`look_camera`, `look_screen`, `watch_start`, `watch_stop`, `recent_frames`, `live_start`, `live_stop`) still work if a client calls them, but are no longer listed. Set `CLC_ADVANCED=1` to list them again.

### Frame memory: what it does and doesn't do

While live mode is on, the server captures a frame every few seconds into an in-memory rolling buffer (`interval_seconds`, default 3; `keep_frames`, default 100, max 300). Each `look` returns the newest frame plus a couple of older ones, and `history` can pull frames from a time window.

- It only saves while the MCP server is running with live mode on. Nothing exists from before `start_live`, and `stop_live` or closing the client discards everything. Frames are not written to disk.
- Claude does not pick frames on its own. It sees the ones `look` attaches (fixed ages) and whatever it asks `history` for; it will not notice something happened 4 minutes ago unless it asks or it falls in one of those samples.
- It is still turn-based: nothing is analysed between your messages, and the camera is in use the whole time live mode is on.
- Each extra frame costs tokens in your client. Use `context: 0` or a longer interval if that matters.
- Tested with mocked capture and a fake clock (21 unit tests); not yet run against a real camera or in a real client for this feature.

### Voice

Our mic and speaker tools (`listen`, `speak`, `live_turn`) are **off by default**. Set `CLC_VOICE=1` in the server's environment to list them; `listen` also needs `faster-whisper` ([steps](INSTALL.md#enable-mcp-microphone-transcription)). Prefer your client's built-in voice where it works with tools. What the official docs say (checked 2026-12-15, not tested by us):

- **Claude:** Anthropic's [voice mode article](https://support.claude.com/en/articles/11101966-use-voice-mode) says Claude can use connected tools such as Gmail and Google Calendar in voice mode on the mobile apps. That is about remote connectors on the phone. This server is a local program on your computer, so the phone app cannot run it. Whether Claude Desktop's voice or dictation works with local extensions like this one is unverified. Dictation (speech turned into typed text) always works with any tool, because it is just typing.
- **ChatGPT:** OpenAI's help material, as quoted in its community forum, says voice mode does not currently support apps, and users report MCP tools not working in voice. Use dictation and the text chat instead. We could not open the OpenAI help page directly to confirm.
- **Gemini Live:** Google's docs say the Live API does not run MCP tools by itself; you need an extra layer such as Google's Agent Development Kit. We found no documented way to attach a local MCP server to the consumer Gemini Live app.

So the dependable combination today is dictation plus text replies. Spoken replies from the client work only where its voice mode supports tools; otherwise use `CLC_VOICE=1` and `speak`, or the standalone app.

### Limits, plainly

- **Turn-based.** The server cannot push video into a chat. Claude only sees a new frame when it calls `look`, once per message you send. It will not notice something happening between your messages.
- Whether a client follows the "look every turn" instructions is up to the client and model. Some clients ask permission for each tool call until you allow it.
- No wake word.
- Each look is a tool call, which costs a little time (a camera capture takes a second or more) and usage.
- For continuous, interruptible, spoken conversation use the standalone app.
- Tested: unit tests with mocked capture (Windows, Linux, macOS on CI) and a real screen capture on macOS. Not tested by us: a live conversation in Claude Desktop, ChatGPT, Antigravity or Codex with a real camera. See [docs/LIVE_TEST.md](docs/LIVE_TEST.md).

## Privacy

Capture and rolling buffers live on your computer. Both the standalone app and the MCP server may briefly write local temporary media files during capture or a CLI request. The standalone app sends selected frames, your prompt, and conversation context to Anthropic through the backend you choose. The MCP server returns requested images or transcripts to your client, which may forward or retain them according to the client and provider's settings. Screen capture can include private windows or other displays, depending on your platform.

The standalone API backend reads `ANTHROPIC_API_KEY` from the local Python server's environment. Keep the key out of browser code, MCP client settings, and the repository. Chrome's built-in speech recognition can send audio to its speech service. For on-device transcription in the standalone app, use the Electron wrapper with faster-whisper. The MCP `listen` tool transcribes locally.

## Verification

Local verification covers the MCP stdio handshake, mocked platform tests, macOS camera and screen capture, local pip, uvx, and pipx installs, and the browser UI with simulated media. See [verification status](INSTALL.md#verification-status) for the limits of those checks and [troubleshooting](TROUBLESHOOTING.md) for device or setup issues.

[MIT License](LICENSE)
