"""`claude-live-cam --selftest`: checks that this machine can capture camera, screen and mic and can speak.
Prints PASS / FAIL / SKIP per check with a fix hint for the current OS. Exit code 1 if any check FAILs.
Mic, speaker and speech-to-text are optional (voice is off by default; use the client's own voice) and only checked with --voice or --speak.
Options: --voice (also check mic, speaker, speech-to-text), --speak (implies --voice, says a phrase), --json, --no-camera / --no-mic."""
import os, sys, json, time, shutil, tempfile
from . import server as S, platform_io as pio

def _is_jpeg(b): return len(b) > 500 and b[:2] == b"\xff\xd8"

def check_ffmpeg():
    S._need_ffmpeg()
    r = S._run([S.FFMPEG, "-version"], timeout=60)
    first = (r.stdout or b"").decode("utf8", "ignore").splitlines()[:1]
    return first[0] if first else "ffmpeg present"

def check_camera():
    t = time.time(); b = S.jpeg_from_camera()
    if not _is_jpeg(b): raise RuntimeError("camera returned data that is not a JPEG")
    return f"{len(b)//1024} KB JPEG in {time.time()-t:.1f}s"

def check_screen():
    t = time.time(); b = S.jpeg_from_screen()
    if not _is_jpeg(b): raise RuntimeError("screen capture returned data that is not a JPEG")
    return f"{len(b)//1024} KB JPEG in {time.time()-t:.1f}s"

def check_mic():
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "m.wav"); S._record(1, wav)
        n = os.path.getsize(wav)
        if n < 4000: raise RuntimeError(f"recording is only {n} bytes")
        return f"recorded 1s ({n//1024} KB)"

def check_speaker(speak=False):
    argv, extra = pio.speak_cmd(S.PLAT, "Claude Live Cam self test. If you can hear this, the speaker works.")
    if speak:
        import subprocess
        subprocess.run(argv, env=dict(os.environ, **extra) if extra else None, timeout=30, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"spoke via {argv[0]} (did you hear it?)"
    return f"speech engine found: {argv[0]} (run with --speak to hear it)"

def check_stt():
    import faster_whisper  # noqa: F401
    return "faster-whisper installed (listen tool can transcribe)"

def run(argv=None):
    argv = argv or []
    results = []
    voice = "--voice" in argv or "--speak" in argv
    def go(name, fn, required=True, hint=None):
        try:
            detail = fn(); results.append((name, "PASS", detail))
        except pio.ToolMissing as e: results.append((name, "FAIL", str(e)))
        except ImportError:
            results.append((name, "SKIP", hint or "optional component missing"))
        except Exception as e:
            results.append((name, "FAIL" if required else "SKIP", str(e).strip() or type(e).__name__))
    print(f"claude-live-cam {S.__version__} self test on {S.PLAT} (python {sys.version.split()[0]})", file=sys.stderr)
    ok_ffmpeg = True
    go("ffmpeg", check_ffmpeg)
    ok_ffmpeg = results[-1][1] == "PASS"
    if ok_ffmpeg:
        if "--no-camera" not in argv: go("camera", check_camera)
        go("screen", check_screen)
        if voice and "--no-mic" not in argv: go("microphone", check_mic)
    else:
        for n in ("camera", "screen"): results.append((n, "SKIP", "needs ffmpeg first"))
    if voice:
        go("speaker", lambda: check_speaker("--speak" in argv))
        go("speech-to-text", check_stt, required=False,
           hint="Optional. Only the `listen` tool needs it: pip install faster-whisper (or uvx --with faster-whisper claude-live-cam)")
    else:
        results.append(("voice (mic/speaker)", "SKIP", "off by default: use your client's built-in voice. Add --voice to check these."))
    if "--json" in argv:
        print(json.dumps([{"check": n, "status": s, "detail": d} for n, s, d in results], indent=2))
    else:
        for n, s, d in results: print(f"[{s}] {n:15} {d}")
        fails = [n for n, s, _ in results if s == "FAIL"]
        print("\nAll required checks passed." if not fails else f"\n{len(fails)} check(s) failed: {', '.join(fails)}. The message after FAIL says how to fix it.")
    return 1 if any(s == "FAIL" for _, s, _ in results) else 0
