"""Claude Live Cam as an MCP server (stdio). Stdlib only; macOS, Windows and Linux (see platform_io.py). Needs ffmpeg on PATH.
Gives an MCP client eyes, ears and a voice:
  look_camera, look_screen, watch_start / watch_stop / recent_frames, listen, speak, list_devices,
and hands-free live mode: live_start / live_turn / live_stop plus a live_mode prompt.
Frames are held in memory only (rolling window) and never written to disk after use.
"""
import sys, os, json, subprocess, tempfile, base64, threading, time, shutil, collections
from . import platform_io as pio

__version__ = "1.1.0"

FFMPEG = shutil.which("ffmpeg") or "/usr/local/bin/ffmpeg"
MAXW = int(os.environ.get("CLC_MAX_WIDTH", "1280"))
SCREEN_W = int(os.environ.get("CLC_SCREEN_WIDTH", "1568"))
CAM = os.environ.get("CLC_CAMERA", "0")        # avfoundation video device index or name
CAM_TIMEOUT = float(os.environ.get("CLC_CAMERA_TIMEOUT", "40"))   # first open can be slow (permission prompt, USB wake-up)
MIC = os.environ.get("CLC_MIC", "")            # audio device index; empty = pick built-in
LOCK = threading.Lock()
BUF = collections.deque(maxlen=60)             # (ts, source, jpeg bytes)
WATCH = {"thread": None, "stop": None, "source": None, "interval": None}
WHISPER = {"model": None}
LIVE = {"on": False}

def log(*a): print(*a, file=sys.stderr, flush=True)

def _run(cmd, timeout=30):
    return subprocess.run(cmd, capture_output=True, timeout=timeout)

PLAT = pio.detect()

def _text(r): return (r.stderr or b"").decode("utf8", "ignore")

def _need_ffmpeg():
    if not (os.path.isabs(FFMPEG) and os.path.exists(FFMPEG)) and not shutil.which(FFMPEG):
        hint = {"mac": "brew install ffmpeg", "windows": "winget install Gyan.FFmpeg (then restart the client)",
                "linux": "sudo apt install ffmpeg (or your distro's package)"}[PLAT]
        raise RuntimeError(f"ffmpeg not found. Install it: {hint}")

def _dshow_lists():
    r = _run(pio.list_devices_cmd("windows", FFMPEG), timeout=40)
    return pio.parse_dshow(_text(r))

def jpeg_from_camera():
    _need_ffmpeg()
    names = _dshow_lists()[0] if PLAT == "windows" else None
    primary, fallback = pio.camera_input_args(PLAT, CAM, names)
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "f.jpg")
        r = _run(pio.camera_cmd(FFMPEG, primary, MAXW, out), timeout=CAM_TIMEOUT)
        if not os.path.exists(out):
            r = _run(pio.camera_cmd(FFMPEG, fallback, MAXW, out), timeout=CAM_TIMEOUT)
        if not os.path.exists(out):
            raise RuntimeError(pio.camera_error(PLAT, _text(r)[-300:]))
        return open(out, "rb").read()

def jpeg_from_screen():
    with tempfile.TemporaryDirectory() as d:
        raw, out = os.path.join(d, "s.png"), os.path.join(d, "s.jpg")
        tried, detail = [], ""
        for label, binary, argv, extra in pio.screen_candidates(PLAT, FFMPEG, raw):
            if not shutil.which(binary) and not os.path.exists(binary): continue
            tried.append(label)
            try:
                env = dict(os.environ, **extra) if extra else None
                r = subprocess.run(argv, capture_output=True, timeout=15, env=env)
                detail = _text(r)[-200:]
            except Exception as e:
                detail = str(e); continue
            if os.path.exists(raw) and os.path.getsize(raw) > 0: break
        else:
            raise RuntimeError(pio.screen_error(PLAT, tried, detail))
        _need_ffmpeg()
        _run([FFMPEG, "-y", "-loglevel", "error", "-i", raw, "-vf", f"scale='min({SCREEN_W},iw)':-2", "-q:v", "3", out])
        return open(out, "rb").read()

def grab(source):
    return jpeg_from_screen() if source == "screen" else jpeg_from_camera()

def img(b): return {"type": "image", "data": base64.b64encode(b).decode(), "mimeType": "image/jpeg"}
def txt(s): return {"type": "text", "text": s}

# ---- tools -----------------------------------------------------------------
def t_look_camera(a):
    n = max(1, min(int(a.get("count", 1)), 6)); gap = float(a.get("interval_seconds", 1))
    out = []
    for i in range(n):
        if i: time.sleep(gap)
        b = jpeg_from_camera(); out += [txt(f"Camera frame {i+1}/{n}"), img(b)]
    return out

def t_look_screen(a):
    return [txt("Screenshot of the main display"), img(jpeg_from_screen())]

def _watch_loop(source, interval, stop):
    while not stop.is_set():
        try:
            b = grab(source)
            with LOCK: BUF.append((time.time(), source, b))
        except Exception as e:
            log("watch error:", e)
        stop.wait(interval)

def t_watch_start(a):
    source = a.get("source", "camera"); interval = max(1.0, float(a.get("interval_seconds", 2)))
    keep = max(1, min(int(a.get("keep_frames", 30)), 120))
    t_watch_stop({})
    global BUF
    with LOCK: BUF = collections.deque(maxlen=keep)
    stop = threading.Event()
    th = threading.Thread(target=_watch_loop, args=(source, interval, stop), daemon=True); th.start()
    WATCH.update(thread=th, stop=stop, source=source, interval=interval)
    return [txt(f"Watching {source}: one frame every {interval:g}s, keeping the last {keep} in memory only. "
                f"Call recent_frames to look at them, watch_stop to end.")]

def t_watch_stop(a):
    if WATCH["stop"]: WATCH["stop"].set()
    was = WATCH["source"]
    WATCH.update(thread=None, stop=None, source=None, interval=None)
    with LOCK: BUF.clear()
    return [txt("Stopped watching and discarded the buffered frames." if was else "Nothing was being watched.")]

def t_recent_frames(a):
    n = max(1, min(int(a.get("count", 3)), 8))
    with LOCK: items = list(BUF)
    if not items:
        return [txt("No frames buffered. Call watch_start first (or use look_camera / look_screen for a single capture).")]
    pick = [items[-1]] if n == 1 else [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)] if len(items) >= n else items
    now = time.time(); out = []
    for ts, src, b in pick: out += [txt(f"{src} frame from {now - ts:.0f}s ago"), img(b)]
    return out

def _record(secs, wav):
    """Record `secs` seconds from the mic to a 16 kHz mono wav. Raises RuntimeError with an OS-specific hint on failure."""
    _need_ffmpeg()
    dsh = _dshow_lists()[1] if PLAT == "windows" else None
    mac = pio.parse_avfoundation(_text(_run(pio.list_devices_cmd("mac", FFMPEG), timeout=40)))[1] if PLAT == "mac" and not MIC else None
    attempts = [pio.mic_input_args(PLAT, MIC, dsh, mac)]
    if pio.mic_alt_args(PLAT, MIC): attempts.append(pio.mic_alt_args(PLAT, MIC))
    r = None
    for inp in attempts:
        r = _run(pio.mic_cmd(FFMPEG, inp, secs, wav), timeout=secs + 20)
        if os.path.exists(wav): break
    if not os.path.exists(wav):
        hint = {"mac": "Grant Microphone access to the app running this MCP server.", "windows": "Check Settings > Privacy & security > Microphone allows desktop apps; use list_devices for names (CLC_MIC).",
                "linux": "Check PulseAudio/PipeWire or ALSA has an input device; set CLC_MIC."}[PLAT]
        raise RuntimeError("Mic capture failed. " + hint + " " + (_text(r)[-300:] if r else ""))

def t_listen(a):
    secs = max(1, min(float(a.get("seconds", 6)), 60))
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "m.wav")
        _record(secs, wav)
        try:
            from faster_whisper import WhisperModel
        except Exception:
            raise RuntimeError("Offline speech-to-text isn't installed (install it with: pip install faster-whisper, or uvx --with faster-whisper claude-live-cam).")
        if WHISPER["model"] is None:
            WHISPER["model"] = WhisperModel(os.environ.get("CLC_STT_MODEL", "base.en"), device="cpu", compute_type="int8")
        segs, _ = WHISPER["model"].transcribe(wav, language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False)
        text = " ".join(s.text.strip() for s in segs).strip()
    return [txt(f"Heard: {text}" if text else "Heard nothing (silence or unclear).")]

def t_speak(a):
    text = str(a.get("text", "")).strip()[:2000]
    if not text: raise RuntimeError("text is empty")
    try:
        argv, extra = pio.speak_cmd(PLAT, text, a.get("voice"))
    except pio.ToolMissing as e:
        raise RuntimeError(str(e))
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     env=dict(os.environ, **extra) if extra else None)
    return [txt("Speaking aloud.")]

def t_list_devices(a):
    note = f"Platform: {PLAT}. Set CLC_CAMERA / CLC_MIC to an index or name to choose a device.\n"
    if PLAT == "linux":
        vids = pio.linux_video_devices() or ["(no /dev/video* found)"]
        lines = ["Cameras:"] + vids
        for label, cmd in (("Microphones (arecord -l):", ["arecord", "-l"]), ("Microphones (pactl):", ["pactl", "list", "short", "sources"])):
            if shutil.which(cmd[0]):
                lines += [label, _run(cmd, timeout=10).stdout.decode("utf8", "ignore").strip()]; break
        return [txt(note + "\n".join(lines))]
    _need_ffmpeg()
    r = _text(_run(pio.list_devices_cmd(PLAT, FFMPEG), timeout=40))
    if PLAT == "windows":
        v, au = pio.parse_dshow(r)
        return [txt(note + "Cameras (index = order):\n" + "\n".join(f"[{i}] {n}" for i, n in enumerate(v)) +
                    "\nMicrophones:\n" + "\n".join(f"[{i}] {n}" for i, n in enumerate(au)))]
    lines = [l.split("] ", 1)[-1] if "AVFoundation indev" in l else l for l in r.splitlines() if "AVFoundation" in l and "WARNING" not in l]
    return [txt(note + "\n".join(lines))]


LIVE_RULES = ("Live mode is ON. Loop: call live_turn (it listens, then returns what the user said plus the latest camera frames), "
              "answer from what you saw and heard, call speak with a short spoken reply, then call live_turn again. "
              "Do this automatically; never wait for the user to say 'capture a frame'. Stop looping when the user says stop, "
              "then call live_stop. If live_turn heard nothing, call it again quietly without speaking.")

def t_live_start(a):
    source = a.get("source", "camera")
    r = t_watch_start({"source": source, "interval_seconds": a.get("interval_seconds", 2), "keep_frames": a.get("keep_frames", 30)})
    LIVE["on"] = True
    return r[:1] + [txt(LIVE_RULES)]

def t_live_stop(a):
    LIVE["on"] = False
    return [txt("Live mode OFF. " + t_watch_stop({})[0]["text"] + " Camera and mic are no longer being used.")]

def t_live_turn(a):
    """One turn: listen (mic + Whisper), then return the transcript with the freshest buffered frames (live capture if none)."""
    secs = max(1, min(float(a.get("seconds", 8)), 30)); n = max(1, min(int(a.get("frames", 2)), 4))
    heard, stt_err = "", None
    try: heard = t_listen({"seconds": secs})[0]["text"]
    except Exception as e: stt_err = str(e)
    with LOCK: items = list(BUF)
    out = []
    if stt_err: out.append(txt(f"Could not listen: {stt_err}"))
    else: out.append(txt(heard))
    if items:
        pick = items[-n:]; now = time.time()
        for ts, src, b in pick: out += [txt(f"{src} frame from {now - ts:.0f}s ago"), img(b)]
    else:
        try: out += [txt("Camera frame (live mode buffer was empty, captured directly)"), img(jpeg_from_camera())]
        except Exception as e: out.append(txt(f"Could not see: {e}"))
    out.append(txt(("" if LIVE["on"] else "(Live mode was not started; call live_start first for a continuous buffer.) ") +
                   "Now reply to what was said, referring to what the frames show. Then call speak with a short reply, then call live_turn again."))
    return out

PROMPTS = {
    "live_mode": ("Start hands-free live mode: Claude looks through the camera and listens through the mic every turn.",
        "Start live mode. Call live_start now. Then repeat without waiting for me: live_turn, answer in one or two sentences using what you heard and saw in the frames, "
        "call speak with that answer, and call live_turn again. At the start of every turn look at the newest frames before answering. "
        "Keep going until I say stop, then call live_stop."),
}

def S(props=None, req=None): return {"type": "object", "properties": props or {}, "required": req or []}
TOOLS = {
    "look_camera": (t_look_camera, "Call proactively, without being asked: capture live frame(s) from the computer's camera so you can see the user's surroundings. When live mode is on, call this (or live_turn) at the start of every user turn. Use count>1 with interval_seconds to see motion over a few seconds.",
        S({"count": {"type": "integer", "description": "frames, 1-6 (default 1)"}, "interval_seconds": {"type": "number", "description": "gap between frames (default 1)"}})),
    "look_screen": (t_look_screen, "Take a screenshot of the user's main display to see what they are working on. Never repeat passwords or keys visible on screen.", S()),
    "watch_start": (t_watch_start, "Start a background rolling buffer of frames (camera or screen) kept in memory only. Read them later with recent_frames.",
        S({"source": {"type": "string", "enum": ["camera", "screen"]}, "interval_seconds": {"type": "number", "description": "default 2"}, "keep_frames": {"type": "integer", "description": "default 30, max 120"}})),
    "watch_stop": (t_watch_stop, "Stop the background buffer and discard its frames.", S()),
    "recent_frames": (t_recent_frames, "Call proactively, without being asked: return evenly spaced frames from the rolling buffer (oldest to newest) to understand what changed recently. In live mode, check this before answering anything about what the user is doing.",
        S({"count": {"type": "integer", "description": "1-8, default 3"}})),
    "listen": (t_listen, "Record from the microphone for a few seconds and return the transcript (offline Whisper). Use to hear the user speak.",
        S({"seconds": {"type": "number", "description": "1-60, default 6"}})),
    "speak": (t_speak, "Say text aloud through the computer's speakers (system voice: macOS say, Windows SAPI, Linux espeak-ng/spd-say). Keep it short and conversational.",
        S({"text": {"type": "string"}, "voice": {"type": "string", "description": "optional voice name (e.g. Samantha on macOS, Microsoft Zira Desktop on Windows)"}}, ["text"])),
    "live_start": (t_live_start, "Start live mode. Call this once when the user says 'start live mode' (or similar). Starts the in-memory frame buffer and tells you the loop: live_turn -> reply -> speak -> live_turn.",
        S({"source": {"type": "string", "enum": ["camera", "screen"]}, "interval_seconds": {"type": "number", "description": "default 2"}, "keep_frames": {"type": "integer", "description": "default 30, max 120"}})),
    "live_turn": (t_live_turn, "Live mode, one call per turn: listens on the mic (offline Whisper) for a few seconds, then returns the transcript plus the latest camera frames. Call automatically, without being asked, then answer, call speak, and call live_turn again. Turn-based, not streaming; no wake word.",
        S({"seconds": {"type": "number", "description": "listen window, 1-30, default 8"}, "frames": {"type": "integer", "description": "latest frames to return, 1-4, default 2"}})),
    "live_stop": (t_live_stop, "End live mode: stop the loop, the frame buffer and discard frames. Call when the user says stop.", S()),
    "list_devices": (t_list_devices, "List available camera and microphone devices.", S()),
}

INSTRUCTIONS = ("Eyes, ears and voice for the user's computer: camera, screen, microphone, speaker. "
    "LIVE MODE: when the user says 'start live mode' (or asks you to watch/listen/talk with them), call live_start once. "
    "While live mode is on, act automatically without being asked to 'capture a frame': call live_turn (listens, then returns the transcript and latest camera frames), "
    "answer from what you heard and saw, call speak with a short spoken reply, then call live_turn again. At the start of every user turn in live mode, "
    "look at fresh frames (live_turn, look_camera or recent_frames) before answering. Stop on 'stop' and call live_stop. "
    "Outside live mode only capture when the request calls for it. This is turn-based, not video streaming, and there is no wake word.")

# ---- JSON-RPC over stdio ----------------------------------------------------
def handle(m):
    meth, mid = m.get("method"), m.get("id")
    if meth == "initialize":
        pv = (m.get("params") or {}).get("protocolVersion", "2025-06-18")
        return {"protocolVersion": pv, "capabilities": {"tools": {}, "prompts": {}}, "serverInfo": {"name": "claude-live-cam", "version": __version__},
                "instructions": INSTRUCTIONS}
    if meth == "ping": return {}
    if meth == "tools/list":
        return {"tools": [{"name": k, "description": v[1], "inputSchema": v[2]} for k, v in TOOLS.items()]}
    if meth == "prompts/list":
        return {"prompts": [{"name": k, "description": v[0]} for k, v in PROMPTS.items()]}
    if meth == "prompts/get":
        p = (m.get("params") or {}).get("name"); v = PROMPTS.get(p)
        if not v: raise ValueError("Unknown prompt")
        return {"description": v[0], "messages": [{"role": "user", "content": txt(v[1])}]}
    if meth == "tools/call":
        p = m.get("params") or {}; t = TOOLS.get(p.get("name"))
        if not t: return {"content": [txt("Unknown tool")], "isError": True}
        try: return {"content": t[0](p.get("arguments") or {})}
        except Exception as e: return {"content": [txt(f"Error: {e}")], "isError": True}
    if mid is None: return None  # notification
    raise KeyError(meth)

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--version" in argv:
        print(f"claude-live-cam {__version__}"); return
    if "--selftest" in argv:
        from . import selftest
        sys.exit(selftest.run(argv))
    if "-h" in argv or "--help" in argv:
        print("claude-live-cam: MCP server (stdio) giving an AI camera, screen, mic and voice.\n"
              "  (no args)     run the MCP server on stdin/stdout\n"
              "  --selftest    check ffmpeg, camera, screen, mic, speaker on this machine (add --speak to hear a test phrase, --json for machine output)\n"
              "  --version"); return
    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try: m = json.loads(line)
        except Exception: continue
        try:
            res = handle(m)
            if m.get("id") is not None and res is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": res}), flush=True)
        except KeyError:
            if m.get("id") is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "Method not found"}}), flush=True)
        except Exception as e:
            if m.get("id") is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32602, "message": str(e)}}), flush=True)
    if WATCH["stop"]: WATCH["stop"].set()

if __name__ == "__main__":
    main()
