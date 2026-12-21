# Claude Live Cam

Talk to Claude while it looks through your camera or at your screen. The app sends a few still frames with each question, so Claude can compare what changed. Claude never sees video, only photos taken from your camera or screen.

## What it does

- Live camera or screen preview in the browser (Chrome or Edge), or in an Electron window on macOS.
- Keeps a rolling frame history in the browser (60 seconds by default) and sends up to three frames per question.
- Type a question, say "Hey Claude" followed by your question, or hold Space or the mic button to talk without the wake word.
- Spoken replies. Press Esc or Stop to interrupt.
- Three backends: a signed-in **Claude Code CLI** (default), the **Anthropic API**, or a signed-in **OpenAI Codex CLI** (`--backend codex`).

## Quick start

You need Python 3.9 or newer, Chrome or Edge, and one backend (Claude Code signed in, an Anthropic API key, or Codex signed in).

```sh
git clone https://github.com/kyle23801-max/AI-video-addon.git
cd AI-video-addon
python3 server.py            # Windows: py -3 server.py
```

Open <http://localhost:8765>, allow the camera and microphone, and ask a question. To try the interface without calling any model, run `python3 server.py --mock`.

Full steps for each backend, the macOS launcher, Electron, and offline voice input are in [INSTALL.md](INSTALL.md). Problems: [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Privacy

The app sends the selected frames, your prompt and the conversation context to Anthropic or OpenAI, depending on the backend you choose. The server runs on your computer and may briefly write temporary media files while handling a request. Screen sharing can include private windows or other displays.

The API backend reads `ANTHROPIC_API_KEY` from the local server's environment. Keep the key out of browser code and out of the repository. Chrome's built-in speech recognition can send audio to Google's speech service; the Electron wrapper with faster-whisper transcribes on your device.

## Tested and not tested

Tested: the browser UI against the mock server with simulated media, wake-word parsing, the Codex backend command and error handling (unit tests with a fake `codex`, plus a real Codex call that read attached test images on macOS), and macOS camera and screen capture in the browser. CI runs the Python and wake-word unit tests on Windows, Linux and macOS.

Not tested: a long live voice conversation end to end, real cameras and microphones on Windows and Linux, and Electron outside macOS.

[MIT License](LICENSE)
