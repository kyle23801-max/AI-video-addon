# Troubleshoot Claude Live Cam

| Symptom | What to check |
| --- | --- |
| The MCP server never connects | Restart the client and confirm the configured command runs with `--version`. Use an absolute executable path if the desktop app sees a different PATH. If a GitHub install fails, check repository access and try the absolute path to a local checkout. |
| FFmpeg is missing only inside the client | Ensure FFmpeg is on the PATH inherited by the client, then restart it. On macOS, GUI apps may omit `/opt/homebrew/bin`. Launch from an environment that includes FFmpeg or configure the server's PATH through the client. |
| No camera or microphone on macOS | In **System Settings → Privacy & Security**, enable Camera or Microphone access for the browser or the application launching the MCP server. For screen capture, check **Screen & System Audio Recording** and restart the application after granting access. |
| No camera or microphone on Windows | In **Settings → Privacy & security**, enable Camera or Microphone access for desktop apps. Close competing camera apps and call `list_devices` to get DirectShow device names. Windows screen capture needs an active desktop session. |
| No capture or speech on Linux | Check the selected node with `ls -l /dev/video*` and your groups with `id -nG`. Your desktop session needs permission to open that node, which can come from a session ACL or the `video` group. For a Snap or Flatpak client, check its camera and microphone permissions. Verify a microphone is available over PulseAudio, PipeWire's PulseAudio compatibility service, or ALSA. Screen capture needs an active desktop and a compatible tool, such as `grim` on supported Wayland compositors, a desktop screenshot utility, or FFmpeg's X11 input. For speech output, install Speech Dispatcher or eSpeak NG. |
| Wrong camera or microphone | Set `CLC_CAMERA` or `CLC_MIC` in the MCP server's environment and restart the client. Use device indices or supported names on macOS and Windows, a device path such as `/dev/video2` for a Linux camera, and an input name or `default` for a Linux microphone. |
| First capture or transcription times out | Try a single camera frame first. Some cameras are slow to wake. The server's `CLC_CAMERA_TIMEOUT` defaults to 40 seconds per attempt, and the client's tool timeout may also need to allow the capture. Whisper's first model download can exceed the client timeout. |
| `listen` cannot transcribe | Follow the [transcription steps](INSTALL.md#enable-mcp-microphone-transcription) for your install method. The first model download requires network access, and the default model is English. |
| The browser page cannot connect or has no media permission | Check that the terminal still shows a running server, that the URL uses its port, and that the browser site settings allow media. Use `--port 8799` with `server.py` and open that port if 8765 is busy. Electron expects 8765. |
| Claude Desktop reports a launch error | Inspect the extension logs or the local MCP server detail. Look for `mcp.log` and `mcp-server-*.log` under `~/Library/Logs/Claude` on macOS, `%LOCALAPPDATA%\Claude\logs` or `%APPDATA%\Claude\logs` on Windows, or `~/.config/Claude/logs` on Linux. |

## Hardware self-test

With the source checkout available, run `python3 mcp_server.py --selftest` to check hardware locally. It attempts a screen capture, a camera capture, and a short mic recording. Use `--no-camera` or `--no-mic` to skip those inputs and `--speak` to hear a test phrase. For an installed server use `claude-live-cam-mcp --selftest`.

## Check what the client can launch

- **Python and uvx** — Try the exact configured command with `--version` appended. If needed, use `command -v python3` or `command -v uvx` on macOS or Linux, or `(Get-Command python).Source` or `(Get-Command uvx).Source` in PowerShell. On Windows, if running `python --version` opens the Microsoft Store, point the manual Desktop JSON at the installed interpreter or use the actual interpreter in your other client settings. Copy the absolute path into the client settings and restart the client.
- **FFmpeg** — Run `ffmpeg -version` and `ffmpeg -devices`. Camera capture needs `avfoundation` on macOS, `dshow` on Windows, or `video4linux2` on Linux. If the terminal sees FFmpeg but the GUI client does not, set the server's PATH through the client to include the FFmpeg directory. See the [FFmpeg install options](INSTALL.md#prerequisites).
- **Standalone backend** — Run `claude --version` from the same terminal as `server.py` when using the default backend. Use `--mock` for a browser UI check without sending a request to Claude.

See [installation options](INSTALL.md) and [verification status](INSTALL.md#verification-status).
