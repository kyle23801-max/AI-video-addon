#!/usr/bin/env python3
"""Claude Live Cam server. Zero dependencies (stdlib only).
Serves the web UI and relays chat requests (text + camera frames) to the Anthropic API, streaming back.
Backends: "cli" (default, uses the Claude Code CLI already logged in on this computer), "api" (ANTHROPIC_API_KEY)
or "codex" (the OpenAI Codex CLI, logged in on this computer; frames are attached with `codex exec --image`).
Usage: python3 server.py [--backend cli|api|codex] [--port 8765] [--mock]
"""
import json, os, sys, urllib.request, urllib.error, argparse, subprocess, tempfile, shutil, base64
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
# Optional offline speech-to-text lives in a venv (faster-whisper). If it exists, run inside it.
_VPY = os.path.join(HERE, ".venv", "bin", "python")
if os.path.exists(_VPY) and os.path.realpath(sys.prefix) != os.path.realpath(os.path.join(HERE, ".venv")) and not os.environ.get("CLC_NOVENV"):
    os.execv(_VPY, [_VPY] + sys.argv)

import threading
STT = {"state": "none", "model": None, "lock": threading.Lock()}
def stt_load():
    try:
        from faster_whisper import WhisperModel
        STT["state"] = "loading"
        STT["model"] = WhisperModel(os.environ.get("CLC_STT_MODEL", "base.en"), device="cpu", compute_type="int8")
        STT["state"] = "ready"
    except Exception as e:
        STT["state"] = "none"; print("offline speech-to-text unavailable:", e, file=sys.stderr)

def stt_run(pcm16):
    import numpy as np
    if STT["state"] != "ready": return None
    a = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
    with STT["lock"]:
        segs, _ = STT["model"].transcribe(a, language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False,
                                          no_speech_threshold=0.6, initial_prompt="Hey Claude, what do you see?")
        return " ".join(x.text.strip() for x in segs).strip()
API = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
SYSTEM = ("You are Claude, talking live with the user through their computer camera and microphone. "
          "Each user turn includes still frames from the camera, oldest first, each labelled with how many seconds ago it was taken; "
          "the last one is 'now'. You cannot see video, only these stills, so infer motion from differences between frames. "
          "Your reply is spoken aloud: be conversational and brief (usually 1-3 sentences), no markdown, lists, or emoji. "
          "Only describe what you can actually see; if the image is dark, blurry or unclear, say so. "
          "Do not volunteer a full scene description unless asked.")
MOCK = False
BACKEND = "cli"
CLAUDE = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
CLI_MODEL = os.environ.get("CLAUDE_MODEL")  # unset = CLI default
CODEX = shutil.which("codex") or os.path.expanduser("~/.local/bin/codex")
CODEX_MODEL = os.environ.get("CODEX_MODEL")  # unset = Codex default

def sweep_stale():
    """Remove leftover frame folders from a crashed/killed earlier run (anything clc-* in the temp dir older than 10 min)."""
    import glob, time
    for d in glob.glob(os.path.join(tempfile.gettempdir(), "clc-*")):
        try:
            if os.path.isdir(d) and time.time() - os.path.getmtime(d) > 600: shutil.rmtree(d, ignore_errors=True)
        except OSError: pass

def run_cli(emit, history, frames, text, extra):
    """Save frames to a temp dir, ask the local `claude` CLI (Read tool only) to look at them, stream text back."""
    d = tempfile.mkdtemp(prefix="clc-")
    try:
        lines = []
        for i, fr in enumerate(frames):
            p = os.path.join(d, f"frame{i+1:02d}.jpg")
            open(p, "wb").write(base64.b64decode(fr["data"]))
            lines.append(f"- {p}  ({fr['label']})")
        convo = "\n".join(f"{'User' if m['role']=='user' else 'You'}: {m['text']}" for m in history if m.get("text"))
        prompt = ((f"Conversation so far:\n{convo}\n\n" if convo else "") +
                  ("Images, oldest first (camera or screen, as labelled). Read these image files with the Read tool before answering (the last is 'now'):\n" + "\n".join(lines) + "\n\n" if lines else "No images available.\n\n") +
                  "User says: " + (text or "(nothing; briefly say what you see.)"))
        cmd = [CLAUDE, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
               "--tools", "Read", "--allowedTools", "Read", "--add-dir", d, "--no-session-persistence",
               "--permission-mode", "dontAsk", "--append-system-prompt", SYSTEM + (" " + extra if extra else "")]
        if CLI_MODEL: cmd += ["--model", CLI_MODEL]
        pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=d)
        pr.stdin.write(prompt); pr.stdin.close()
        sent = False; err = None
        for line in pr.stdout:
            try: ev = json.loads(line)
            except ValueError: continue
            if ev.get("type") == "stream_event":
                e = ev.get("event", {})
                if e.get("type") == "content_block_delta" and e["delta"].get("type") == "text_delta":
                    emit({"t": e["delta"]["text"]}); sent = True
            elif ev.get("type") == "result":
                if ev.get("is_error"): err = ev.get("result") or "claude CLI error"
                elif not sent and ev.get("result"): emit({"t": ev["result"]}); sent = True
        pr.wait(timeout=10)
        if err: return emit({"error": err})
        if not sent: return emit({"error": "claude CLI returned nothing: " + (pr.stderr.read() or "")[:300]})
        emit({"done": True})
    finally:
        shutil.rmtree(d, ignore_errors=True)

def build_codex_cmd(d, paths, out):
    """Command line for one read-only, throwaway Codex turn. Prompt goes on stdin; images are attached with --image."""
    cmd = [CODEX, "exec", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only", "--color", "never", "-C", d, "-o", out]
    if CODEX_MODEL: cmd += ["--model", CODEX_MODEL]
    if paths: cmd += ["--image", ",".join(paths)]
    return cmd

def run_codex(emit, history, frames, text, extra):
    """Same job as run_cli, through `codex exec`. Codex returns the whole reply at once (no token streaming here)."""
    d = tempfile.mkdtemp(prefix="clc-")
    try:
        paths, lines = [], []
        for i, fr in enumerate(frames):
            p = os.path.join(d, f"frame{i+1:02d}.jpg")
            open(p, "wb").write(base64.b64decode(fr["data"]))
            paths.append(p); lines.append(f"Image {i+1}: {fr['label']}")
        convo = "\n".join(f"{'User' if m['role']=='user' else 'You'}: {m['text']}" for m in history if m.get("text"))
        prompt = (SYSTEM + (" " + extra if extra else "") + " Do not run commands or edit files; just answer.\n\n" +
                  (f"Conversation so far:\n{convo}\n\n" if convo else "") +
                  ("The attached images, oldest first (the last is 'now'):\n" + "\n".join(lines) + "\n\n" if lines else "No images available.\n\n") +
                  "User says: " + (text or "(nothing; briefly say what you see.)"))
        out = os.path.join(d, "reply.txt")
        pr = subprocess.run(build_codex_cmd(d, paths, out), input=prompt, capture_output=True, text=True, timeout=180, cwd=d)
        reply = open(out).read().strip() if os.path.exists(out) else ""
        if pr.returncode != 0 and not reply: return emit({"error": "codex failed: " + (pr.stderr or pr.stdout or "")[-300:]})
        if not reply: return emit({"error": "codex returned nothing: " + (pr.stderr or "")[-300:]})
        emit({"t": reply}); emit({"done": True})
    except subprocess.TimeoutExpired:
        emit({"error": "codex timed out after 180 s"})
    finally:
        shutil.rmtree(d, ignore_errors=True)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/status":
            return self._send(200, json.dumps({"key": MOCK or (os.path.exists(CLAUDE) if BACKEND == "cli" else os.path.exists(CODEX) if BACKEND == "codex" else bool(os.environ.get("ANTHROPIC_API_KEY"))), "model": (CLI_MODEL or "default") if BACKEND == "cli" else (CODEX_MODEL or "default") if BACKEND == "codex" else MODEL, "mock": MOCK, "backend": BACKEND, "stt": STT["state"]}))
        if p == "/": p = "/index.html"
        f = os.path.normpath(os.path.join(HERE, "static", p.lstrip("/")))
        if not f.startswith(os.path.join(HERE, "static")) or not os.path.isfile(f):
            return self._send(404, "not found", "text/plain")
        ct = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}.get(os.path.splitext(f)[1], "application/octet-stream")
        self._send(200, open(f, "rb").read(), ct + "; charset=utf-8")
    def do_POST(self):
        if self.path.startswith("/api/open"):  # open the macOS privacy pane (whitelisted)
            pane = {"mic": "Privacy_Microphone", "camera": "Privacy_Camera", "screen": "Privacy_ScreenCapture"}.get(self.path.split("pane=")[-1])
            if pane and sys.platform == "darwin": subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?" + pane])
            return self._send(200, "{}")
        if self.path == "/api/stt":  # body: raw 16 kHz mono int16 PCM
            try:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                t = stt_run(body)
                return self._send(200, json.dumps({"text": t or ""}) if t is not None else json.dumps({"error": "stt not ready"}))
            except Exception as e: return self._send(500, json.dumps({"error": str(e)}))
        if self.path != "/api/chat": return self._send(404, "{}")
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            history = req.get("history", [])[-20:]           # [{role, text}] text only
            frames = req.get("frames", [])                   # [{label, data(base64 jpeg)}]
            text = req.get("text", "").strip()
            extra = req.get("system", "")
        except Exception as e:
            return self._send(400, json.dumps({"error": str(e)}))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache"); self.end_headers()
        def emit(obj):
            self.wfile.write(("data: " + json.dumps(obj) + "\n\n").encode()); self.wfile.flush()
        try:
            if MOCK:
                for w in f"Mock reply. I got {len(frames)} frames and you said: {text}. ".split(" "):
                    emit({"t": w + " "})
                return emit({"done": True})
            if BACKEND == "cli": return run_cli(emit, history, frames, text, extra)
            if BACKEND == "codex": return run_codex(emit, history, frames, text, extra)
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key: return emit({"error": "ANTHROPIC_API_KEY is not set on the server."})
            msgs = [{"role": m["role"], "content": m["text"]} for m in history if m.get("text")]
            content = []
            for fr in frames:
                content.append({"type": "text", "text": fr["label"] + ":"})
                content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": fr["data"]}})
            content.append({"type": "text", "text": text or "(The user said nothing; briefly say what you see.)"})
            msgs.append({"role": "user", "content": content})
            # merge consecutive same-role messages (API requires alternation)
            merged = []
            for m in msgs:
                if merged and merged[-1]["role"] == m["role"]:
                    a, b = merged[-1]["content"], m["content"]
                    a = [{"type": "text", "text": a}] if isinstance(a, str) else a
                    b = [{"type": "text", "text": b}] if isinstance(b, str) else b
                    merged[-1]["content"] = a + b
                else: merged.append(m)
            while merged and merged[0]["role"] != "user": merged.pop(0)
            body = json.dumps({"model": MODEL, "max_tokens": 400, "stream": True,
                               "system": SYSTEM + (" " + extra if extra else ""), "messages": merged}).encode()
            r = urllib.request.Request(API, body, {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
            with urllib.request.urlopen(r, timeout=60) as resp:
                for line in resp:
                    line = line.decode().strip()
                    if not line.startswith("data:"): continue
                    try: ev = json.loads(line[5:])
                    except ValueError: continue
                    if ev.get("type") == "content_block_delta" and ev["delta"].get("type") == "text_delta":
                        emit({"t": ev["delta"]["text"]})
                    elif ev.get("type") == "error":
                        return emit({"error": ev["error"].get("message", "API error")})
            emit({"done": True})
        except urllib.error.HTTPError as e:
            try: msg = json.loads(e.read())["error"]["message"]
            except Exception: msg = str(e)
            try: emit({"error": f"API {e.code}: {msg}"})
            except Exception: pass
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as e:
            try: emit({"error": str(e)})
            except Exception: pass

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--backend", choices=["cli", "api", "codex"], default=os.environ.get("CLC_BACKEND", "cli"))
    ap.add_argument("--mock", action="store_true", help="no API calls; for UI testing")
    a = ap.parse_args(); MOCK = a.mock; BACKEND = a.backend
    if BACKEND == "api" and not MOCK and not os.environ.get("ANTHROPIC_API_KEY"):
        print("Warning: ANTHROPIC_API_KEY not set. Set it, then restart.", file=sys.stderr)
    print(f"Claude Live Cam on http://localhost:{a.port}  ({BACKEND}{', MOCK' if MOCK else ''})")
    threading.Thread(target=stt_load, daemon=True).start()
    sweep_stale()
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
