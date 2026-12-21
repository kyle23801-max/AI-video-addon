# Install Claude Live Cam

Claude Live Cam is a local app: a small Python server (standard library only) plus a browser page, with an optional Electron wrapper on macOS. Everything runs on the computer that has the camera.

## Prerequisites

- **Python 3.9 or newer.** On Windows use `py -3` where this guide says `python3`.
- **Chrome or Edge** for the browser app.
- **One backend:** Claude Code (default), an Anthropic API key, or the OpenAI Codex CLI.
- **Git**, or download the repository as a ZIP.

```sh
git clone https://github.com/kyle23801-max/AI-video-addon.git
cd AI-video-addon
```

## Run the app (macOS, Windows, Linux)

```sh
python3 server.py
```

Open <http://localhost:8765> in Chrome or Edge and allow camera and microphone access. To share a display or window, switch the source to **Screen** and choose it in the browser picker. To check the interface without contacting any model, run `python3 server.py --mock` and send a typed question.

Type a question, say "Hey Claude" followed by the question, or hold Space or the mic button to talk. Press Esc or Stop to interrupt a reply.

On macOS, `./run.sh` starts the server and opens a browser tab. `bash build_app.sh` creates a Finder launcher at `~/Applications/Claude Live Cam.app` that opens a dedicated Chrome or Edge window; run it from a checkout you plan to keep in place.

## Choose a backend

### Claude Code (default)

Install [Claude Code](https://code.claude.com/docs/en/quickstart) and sign in. Check that `claude --version` works in the same terminal, then run `python3 server.py`.

### Anthropic API

Set `ANTHROPIC_API_KEY` only in the environment of the local server, then run:

```sh
python3 server.py --backend api
```

Set `CLAUDE_MODEL` if your account needs a different model. On macOS the launchers read a private `~/.claude-live-cam.env` outside the checkout; put `CLC_BACKEND=api` and the key there. The browser never sees the key.

### OpenAI Codex CLI

With the Codex CLI installed and signed in (`codex login`):

```sh
python3 server.py --backend codex
```

You can also set `CLC_BACKEND=codex`; `CODEX_MODEL` picks a model. Each question attaches the selected frames with `codex exec --image` in a read-only, throwaway session. Replies appear all at once and take several seconds.

## Electron on macOS

The Electron wrapper uses the same local server and defaults to on-device voice input. Close any other instance first, because it uses port 8765.

```sh
cd electron
npm ci
npm exec -- electron .
```

For offline voice, install faster-whisper into a `.venv` in the repository root so the server selects it automatically. The first run needs internet to download the model.

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install faster-whisper
```

For a Finder app, run `bash build_electron_app.sh` from the repository root after `npm ci`. It creates `~/Applications/Claude Live Cam (Electron).app` and expects the checkout at `~/claude-live-cam`. The packaging script is macOS-only. On Windows and Linux use the browser entry point.

On Windows, offline transcription works the same way: create a venv, install faster-whisper into it, and start `server.py` with that venv's `Scripts\python.exe`. Chrome falls back to local transcription when its speech service fails.

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Verification status

Tested: the browser UI headlessly with simulated media and the mock server, wake-word parsing, Codex backend unit tests with a fake `codex`, a real Codex call on macOS that read attached test images, and macOS camera and screen capture. CI runs the Python and wake-word tests on Windows, Linux and macOS.

Not tested: a long end-to-end voice conversation, real cameras and microphones on Windows and Linux, the Anthropic API backend with a live key, and Electron outside macOS.
