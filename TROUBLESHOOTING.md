# Troubleshoot Claude Live Cam

| Symptom | What to check |
| --- | --- |
| The page cannot connect | Confirm the terminal still shows the running server and the URL uses its port. If 8765 is busy, start with `--port 8799` and open that port. Electron expects 8765. |
| No camera or microphone prompt | Check the browser's site settings for `localhost` and allow Camera and Microphone. Use Chrome or Edge. |
| No camera or microphone on macOS | **System Settings → Privacy & Security**: enable Camera and Microphone for your browser or app. For screen sharing, enable **Screen & System Audio Recording** and restart the browser. |
| No camera or microphone on Windows | **Settings → Privacy & security**: allow Camera and Microphone for desktop apps, and close other apps using the camera. |
| No camera on Linux | Check `ls -l /dev/video*` and `id -nG`. Your session needs permission to open the camera device, from a session ACL or the `video` group. For a Snap or Flatpak browser, check its permissions. |
| Claude does not answer | The default backend runs the `claude` command. Run `claude --version` in the terminal you started `server.py` from and make sure you are signed in. Use `--mock` to check the interface alone. |
| API backend fails | Set `ANTHROPIC_API_KEY` in the server's environment and start with `--backend api`. If your account needs another model, set `CLAUDE_MODEL`. |
| Codex backend fails | Run `codex --version` and `codex login`, then start with `--backend codex`. `CODEX_MODEL` picks a model. Replies arrive all at once. |
| Voice input does not work | Chrome's speech recognition needs a network connection. For on-device transcription use the Electron wrapper or install faster-whisper into a `.venv` next to `server.py` (see INSTALL.md). |
