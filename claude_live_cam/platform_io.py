"""Platform layer for Claude Live Cam: builds the OS-specific commands for camera, screen, mic and speech.
Pure functions (they only build argument lists) so they can be unit-tested with mocked tools on any OS.
Stdlib only. Windows and Linux paths are written from the ffmpeg / OS docs and covered by mocked tests;
they have not been run on real Windows or Linux machines.
"""
import sys, os, re, shutil, glob

def detect(platform=None):
    p = platform or sys.platform
    if p.startswith("darwin") or p == "mac": return "mac"
    if p.startswith("win") or p == "windows": return "windows"
    return "linux"

class ToolMissing(RuntimeError):
    pass

def which(name):
    return shutil.which(name)

# ---- ffmpeg device listing --------------------------------------------------
def list_devices_cmd(plat, ffmpeg):
    if plat == "mac": return [ffmpeg, "-f", "avfoundation", "-list_devices", "true", "-i", ""]
    if plat == "windows": return [ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"]
    return None  # linux: enumerate /dev/video* and arecord/pactl instead

def parse_dshow(stderr):
    """Return (video_names, audio_names) from `ffmpeg -list_devices true -f dshow -i dummy` output.
    Handles both the old format (section headers) and the new one ('"Name" (video)' suffixes)."""
    video, audio, section = [], [], None
    for line in stderr.splitlines():
        if "DirectShow video devices" in line: section = "v"; continue
        if "DirectShow audio devices" in line: section = "a"; continue
        if "Alternative name" in line: continue
        m = re.search(r'"([^"]+)"\s*(?:\((video|audio|none)[^)]*\))?\s*$', line)
        if not m: continue
        name, kind = m.group(1), m.group(2)
        if kind == "video" or (kind is None and section == "v"): video.append(name)
        elif kind == "audio" or (kind is None and section == "a"): audio.append(name)
    return video, audio

def parse_avfoundation(stderr):
    """Return (video, audio) lists of (index, name)."""
    video, audio, sect = [], [], None
    for line in stderr.splitlines():
        if "AVFoundation video devices" in line: sect = "v"; continue
        if "AVFoundation audio devices" in line: sect = "a"; continue
        m = re.search(r"\[(\d+)\]\s+(.+)$", line)
        if m and sect:
            (video if sect == "v" else audio).append((m.group(1), m.group(2).strip()))
    return video, audio

def linux_video_devices():
    return sorted(glob.glob("/dev/video*"), key=lambda s: int(re.sub(r"\D", "", s) or 0))

# ---- camera -----------------------------------------------------------------
def camera_input_args(plat, cam, dshow_names=None):
    """ffmpeg input args for the camera. cam: index or name (env CLC_CAMERA).
    On Windows an index is resolved against dshow_names (list from parse_dshow)."""
    if plat == "mac":
        return ["-f", "avfoundation", "-framerate", "30", "-video_size", "1280x720", "-i", cam], \
               ["-f", "avfoundation", "-framerate", "30", "-i", cam]
    if plat == "windows":
        name = cam
        if cam.isdigit():
            if not dshow_names:
                raise RuntimeError("No DirectShow camera found. Plug in or enable a camera (Settings > Privacy > Camera must allow desktop apps), "
                                   "or set CLC_CAMERA to the exact device name shown by list_devices.")
            i = int(cam)
            if i >= len(dshow_names): raise RuntimeError(f"CLC_CAMERA={cam} but only {len(dshow_names)} camera(s) found: {dshow_names}")
            name = dshow_names[i]
        return ["-f", "dshow", "-video_size", "1280x720", "-i", f"video={name}"], ["-f", "dshow", "-i", f"video={name}"]
    dev = cam if not cam.isdigit() else f"/dev/video{cam}"
    return ["-f", "v4l2", "-video_size", "1280x720", "-i", dev], ["-f", "v4l2", "-i", dev]

def camera_cmd(ffmpeg, input_args, maxw, out):
    # grab ~12 frames and keep the last so auto-exposure settles
    return [ffmpeg, "-y", "-loglevel", "error"] + input_args + ["-frames:v", "12", "-vf", f"scale='min({maxw},iw)':-2", "-update", "1", "-q:v", "4", out]

def camera_error(plat, detail=""):
    hint = {"mac": "Grant camera access to the app running this MCP server (System Settings > Privacy & Security > Camera).",
            "windows": "Check Settings > Privacy & security > Camera allows desktop apps, that no other app holds the camera, and use list_devices to find the device name (CLC_CAMERA).",
            "linux": "Check /dev/video* exists and your user is in the 'video' group; use list_devices, and set CLC_CAMERA to an index or a /dev/videoN path."}[plat]
    return "Camera capture failed. " + hint + " " + detail

# ---- screen -----------------------------------------------------------------
_PS_SHOT = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
            "$g=[System.Drawing.Graphics]::FromImage($bmp);"
            "$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size);"
            "$bmp.Save($env:CLC_OUT,[System.Drawing.Imaging.ImageFormat]::Png);$g.Dispose();$bmp.Dispose()")

def screen_candidates(plat, ffmpeg, out, env=None):
    """Ordered list of (label, binary-to-check, argv, extra_env) to try for a screenshot written to `out`."""
    env = os.environ if env is None else env
    if plat == "mac":
        return [("screencapture", "screencapture", ["screencapture", "-x", "-C", out], None)]
    if plat == "windows":
        return [("PowerShell/.NET", "powershell", ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_SHOT], {"CLC_OUT": out}),
                ("ffmpeg gdigrab", ffmpeg, [ffmpeg, "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", "1", "-i", "desktop", "-frames:v", "1", out], None)]
    wayland = bool(env.get("WAYLAND_DISPLAY")); x11 = bool(env.get("DISPLAY"))
    c = []
    if wayland:
        c.append(("grim", "grim", ["grim", out], None))
    c += [("gnome-screenshot", "gnome-screenshot", ["gnome-screenshot", "-f", out], None),
          ("spectacle", "spectacle", ["spectacle", "-b", "-n", "-f", "-o", out], None),
          ("scrot", "scrot", ["scrot", "-o", out], None),
          ("imagemagick import", "import", ["import", "-window", "root", out], None)]
    if x11:
        c.append(("ffmpeg x11grab", ffmpeg, [ffmpeg, "-y", "-loglevel", "error", "-f", "x11grab", "-i", env.get("DISPLAY"), "-frames:v", "1", out], None))
    return c

def screen_error(plat, tried, detail=""):
    hint = {"mac": "Grant Screen Recording to the app running this MCP server (System Settings > Privacy & Security > Screen & System Audio Recording), then restart it.",
            "windows": "Needs PowerShell (built in) or ffmpeg on PATH. Locked sessions and some remote-desktop sessions can't be captured.",
            "linux": "Install one of: grim (Wayland), gnome-screenshot, scrot, spectacle, imagemagick, or ffmpeg (X11). Needs a running desktop session (DISPLAY or WAYLAND_DISPLAY)."}[plat]
    return f"Screen capture failed (tried: {', '.join(tried) or 'nothing available'}). {hint} {detail}".strip()

# ---- microphone -------------------------------------------------------------
def mic_input_args(plat, mic, dshow_audio=None, mac_audio=None):
    """ffmpeg input args for the mic. mic: CLC_MIC (index/name), empty = default/built-in."""
    if plat == "mac":
        idx = mic
        if not idx:
            idx = "0"
            for i, name in (mac_audio or []):
                if "MacBook" in name or "Built-in" in name: idx = i; break
            else:
                if mac_audio: idx = mac_audio[0][0]
        return ["-f", "avfoundation", "-i", f":{idx}"]
    if plat == "windows":
        name = mic
        if not name or name.isdigit():
            if not dshow_audio: raise RuntimeError("No DirectShow microphone found. Check Settings > Privacy & security > Microphone, or set CLC_MIC to a name from list_devices.")
            i = int(name) if name else 0
            if i >= len(dshow_audio): raise RuntimeError(f"CLC_MIC={mic} but only {len(dshow_audio)} mic(s) found: {dshow_audio}")
            name = dshow_audio[i]
        return ["-f", "dshow", "-i", f"audio={name}"]
    return ["-f", "pulse", "-i", mic or "default"]

def mic_alt_args(plat, mic):
    """Fallback input for Linux when PulseAudio/PipeWire-pulse is absent."""
    return ["-f", "alsa", "-i", mic or "default"] if plat == "linux" else None

def mic_cmd(ffmpeg, input_args, secs, wav):
    return [ffmpeg, "-y", "-loglevel", "error"] + input_args + ["-t", str(secs), "-ac", "1", "-ar", "16000", wav]

# ---- speech out -------------------------------------------------------------
_PS_SPEAK = ("Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
             "if($env:CLC_VOICE){try{$s.SelectVoice($env:CLC_VOICE)}catch{}};$s.Speak($env:CLC_TEXT)")

def speak_cmd(plat, text, voice=None, which_fn=None):
    which_fn = which_fn or which
    """Returns (argv, extra_env). Text goes through an env var on Windows so it is never parsed as PowerShell code."""
    if plat == "mac":
        if not which_fn("say"): raise ToolMissing("`say` not found.")
        return ["say"] + (["-v", voice] if voice else []) + [text], None
    if plat == "windows":
        if not which_fn("powershell"): raise ToolMissing("PowerShell not found; it is needed for Windows speech (SAPI).")
        env = {"CLC_TEXT": text}
        if voice: env["CLC_VOICE"] = voice
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_SPEAK], env
    for b in ("spd-say", "espeak-ng", "espeak"):
        if which_fn(b):
            if b == "spd-say": return ["spd-say"] + (["-y", voice] if voice else []) + ["--", text], None
            return [b] + (["-v", voice] if voice else []) + ["--", text], None
    raise ToolMissing("No speech engine found. Install one: `sudo apt install espeak-ng` (or speech-dispatcher for spd-say).")
