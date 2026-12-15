"""Unit tests for the cross-platform layer. Windows/Linux are tested with mocked tools (command construction,
parsing, fallbacks, error messages) and are NOT run on real Windows/Linux machines. Usage: python3 test/platform_test.py"""
import sys, os, unittest, subprocess, tempfile
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from claude_live_cam import platform_io as pio, server

DSHOW_NEW = '''[dshow @ 0x1] "Integrated Camera" (video)
[dshow @ 0x1]   Alternative name "@device_pnp_x"
[dshow @ 0x1] "Microphone Array (Realtek)" (audio)
[dshow @ 0x1]   Alternative name "@device_cm_y"
[dshow @ 0x1] "OBS Virtual Camera" (video)
'''
DSHOW_OLD = '''[dshow @ 0x1] DirectShow video devices (some may be both video and audio devices)
[dshow @ 0x1]  "HD WebCam"
[dshow @ 0x1]     Alternative name "@device_pnp"
[dshow @ 0x1] DirectShow audio devices
[dshow @ 0x1]  "Mic (USB)"
'''
AVF = '''[AVFoundation indev @ 0x1] AVFoundation video devices:
[AVFoundation indev @ 0x1] [0] FaceTime HD Camera
[AVFoundation indev @ 0x1] AVFoundation audio devices:
[AVFoundation indev @ 0x1] [0] External Mic
[AVFoundation indev @ 0x1] [1] MacBook Pro Microphone
'''

class Detect(unittest.TestCase):
    def test(self):
        self.assertEqual(pio.detect("darwin"), "mac"); self.assertEqual(pio.detect("win32"), "windows")
        self.assertEqual(pio.detect("linux"), "linux"); self.assertEqual(pio.detect("freebsd13"), "linux")

class Parse(unittest.TestCase):
    def test_dshow_new(self): self.assertEqual(pio.parse_dshow(DSHOW_NEW), (["Integrated Camera", "OBS Virtual Camera"], ["Microphone Array (Realtek)"]))
    def test_dshow_old(self): self.assertEqual(pio.parse_dshow(DSHOW_OLD), (["HD WebCam"], ["Mic (USB)"]))
    def test_avf(self): self.assertEqual(pio.parse_avfoundation(AVF), ([("0", "FaceTime HD Camera")], [("0", "External Mic"), ("1", "MacBook Pro Microphone")]))

class Camera(unittest.TestCase):
    def test_mac(self): self.assertEqual(pio.camera_input_args("mac", "0")[0][:2], ["-f", "avfoundation"])
    def test_win_index(self):
        a, _ = pio.camera_input_args("windows", "1", ["A", "B"]); self.assertEqual(a[-1], "video=B"); self.assertIn("dshow", a)
    def test_win_name(self): self.assertEqual(pio.camera_input_args("windows", "My Cam", [])[0][-1], "video=My Cam")
    def test_win_none(self):
        with self.assertRaisesRegex(RuntimeError, "No DirectShow camera"): pio.camera_input_args("windows", "0", [])
    def test_win_range(self):
        with self.assertRaisesRegex(RuntimeError, "only 1"): pio.camera_input_args("windows", "3", ["A"])
    def test_linux(self):
        self.assertEqual(pio.camera_input_args("linux", "2")[0][-1], "/dev/video2"); self.assertEqual(pio.camera_input_args("linux", "/dev/video9")[0][-1], "/dev/video9")
        self.assertIn("v4l2", pio.camera_input_args("linux", "0")[0])
    def test_cmd(self):
        c = pio.camera_cmd("ffmpeg", ["-f", "v4l2", "-i", "/dev/video0"], 1280, "o.jpg"); self.assertEqual(c[-1], "o.jpg"); self.assertIn("12", c)

class Screen(unittest.TestCase):
    def labels(self, plat, env=None): return [c[0] for c in pio.screen_candidates(plat, "ffmpeg", "o.png", env or {})]
    def test_mac(self): self.assertEqual(self.labels("mac"), ["screencapture"])
    def test_win(self):
        c = pio.screen_candidates("windows", "ffmpeg", "C:\\o.png"); self.assertEqual([x[0] for x in c], ["PowerShell/.NET", "ffmpeg gdigrab"])
        self.assertEqual(c[0][3], {"CLC_OUT": "C:\\o.png"}); self.assertNotIn("C:\\o.png", c[0][2][-1])
    def test_linux_wayland(self): self.assertEqual(self.labels("linux", {"WAYLAND_DISPLAY": "w0"})[0], "grim")
    def test_linux_x11(self):
        l = self.labels("linux", {"DISPLAY": ":0"}); self.assertNotIn("grim", l); self.assertEqual(l[-1], "ffmpeg x11grab")
    def test_linux_headless(self): self.assertNotIn("ffmpeg x11grab", self.labels("linux", {}))
    def test_error(self):
        self.assertIn("grim", pio.screen_error("linux", [])); self.assertIn("nothing available", pio.screen_error("linux", []))

class Mic(unittest.TestCase):
    def test_mac_builtin(self): self.assertEqual(pio.mic_input_args("mac", "", mac_audio=[("0", "External Mic"), ("1", "MacBook Pro Microphone")])[-1], ":1")
    def test_mac_env(self): self.assertEqual(pio.mic_input_args("mac", "3")[-1], ":3")
    def test_win(self): self.assertEqual(pio.mic_input_args("windows", "", dshow_audio=["Mic1"])[-1], "audio=Mic1")
    def test_win_none(self):
        with self.assertRaises(RuntimeError): pio.mic_input_args("windows", "", dshow_audio=[])
    def test_linux(self):
        self.assertEqual(pio.mic_input_args("linux", ""), ["-f", "pulse", "-i", "default"]); self.assertEqual(pio.mic_alt_args("linux", "")[1], "alsa"); self.assertIsNone(pio.mic_alt_args("mac", ""))

class Speak(unittest.TestCase):
    def w(self, *have): return lambda n: n if n in have else None
    def test_mac(self): self.assertEqual(pio.speak_cmd("mac", "hi", "Samantha", self.w("say"))[0], ["say", "-v", "Samantha", "hi"])
    def test_win_injection_safe(self):
        argv, env = pio.speak_cmd("windows", "'; Remove-Item x #", "Zira", self.w("powershell"))
        self.assertEqual(env, {"CLC_TEXT": "'; Remove-Item x #", "CLC_VOICE": "Zira"}); self.assertNotIn("Remove-Item", " ".join(argv))
    def test_linux_prefers_spd(self): self.assertEqual(pio.speak_cmd("linux", "hi", None, self.w("spd-say", "espeak-ng"))[0], ["spd-say", "--", "hi"])
    def test_linux_espeak(self): self.assertEqual(pio.speak_cmd("linux", "-rm", None, self.w("espeak-ng"))[0], ["espeak-ng", "--", "-rm"])
    def test_linux_none(self):
        with self.assertRaisesRegex(pio.ToolMissing, "espeak-ng"): pio.speak_cmd("linux", "hi", None, self.w())
    def test_win_no_ps(self):
        with self.assertRaises(pio.ToolMissing): pio.speak_cmd("windows", "hi", None, self.w())

class ServerWiring(unittest.TestCase):
    def test_speak_missing_is_clean_error(self):
        with mock.patch.object(server, "PLAT", "linux"), mock.patch.object(pio, "which", lambda n: None):
            with self.assertRaisesRegex(RuntimeError, "No speech engine"): server.t_speak({"text": "hi"})
    def test_speak_popen_called_windows(self):
        with mock.patch.object(server, "PLAT", "windows"), mock.patch.object(pio, "which", lambda n: n), mock.patch("subprocess.Popen") as P:
            server.t_speak({"text": "hello"}); self.assertEqual(P.call_args.kwargs["env"]["CLC_TEXT"], "hello")
    def test_no_ffmpeg_error(self):
        with mock.patch.object(server, "FFMPEG", "/nonexistent/ffmpeg"), mock.patch.object(server, "PLAT", "windows"):
            with self.assertRaisesRegex(RuntimeError, "winget"): server.jpeg_from_camera()
    def test_screen_linux_fallback_chain(self):
        calls = []
        def fake_run(argv, **kw):
            calls.append(argv[0])
            if argv[0] == "scrot": open(argv[-1], "wb").write(b"png")
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        def fake_which(n): return n if n in ("grim", "scrot", "ffmpeg") else None
        with mock.patch.object(server, "PLAT", "linux"), mock.patch.object(pio.os, "environ", {"WAYLAND_DISPLAY": "w"}), \
             mock.patch("shutil.which", fake_which), mock.patch("subprocess.run", fake_run), mock.patch.object(server, "_need_ffmpeg"), \
             mock.patch.object(server, "_run", lambda argv, timeout=30: (open(argv[-1], "wb").write(b"\xff\xd8jpg"), subprocess.CompletedProcess(argv, 0, b"", b""))[1]):
            out = server.jpeg_from_screen()
        self.assertEqual(calls, ["grim", "scrot"]); self.assertEqual(out[:2], b"\xff\xd8")
    def test_screen_linux_nothing_installed(self):
        with mock.patch.object(server, "PLAT", "linux"), mock.patch("shutil.which", lambda n: None):
            with self.assertRaisesRegex(RuntimeError, "nothing available"): server.jpeg_from_screen()
    def test_camera_windows_flow(self):
        seen = []
        def fake_run(argv, timeout=30):
            seen.append(argv)
            if "-list_devices" in argv: return subprocess.CompletedProcess(argv, 1, b"", DSHOW_NEW.encode())
            open(argv[-1], "wb").write(b"\xff\xd8x"); return subprocess.CompletedProcess(argv, 0, b"", b"")
        with mock.patch.object(server, "PLAT", "windows"), mock.patch.object(server, "CAM", "1"), mock.patch.object(server, "_need_ffmpeg"), mock.patch.object(server, "_run", fake_run):
            self.assertEqual(server.jpeg_from_camera()[:2], b"\xff\xd8")
        self.assertIn("video=OBS Virtual Camera", seen[-1])
    def test_list_devices_linux(self):
        with mock.patch.object(server, "PLAT", "linux"), mock.patch.object(pio, "linux_video_devices", lambda: ["/dev/video0"]), mock.patch("shutil.which", lambda n: None):
            self.assertIn("/dev/video0", server.t_list_devices({})[0]["text"])

class LiveMode(unittest.TestCase):
    def setUp(self):
        server.BUF.clear(); server.LIVE["on"] = False
    def test_tools_listed_and_descriptions(self):
        tools = {t["name"]: t["description"] for t in server.handle({"method": "tools/list", "id": 1})["tools"]}
        for n in ("live_start", "live_turn", "live_stop"): self.assertIn(n, tools)
        self.assertIn("proactively", tools["look_camera"]); self.assertIn("proactively", tools["recent_frames"])
    def test_instructions_and_prompts(self):
        r = server.handle({"method": "initialize", "id": 1, "params": {}})
        self.assertIn("live_turn", r["instructions"]); self.assertIn("without being asked", r["instructions"]); self.assertIn("prompts", r["capabilities"])
        self.assertEqual(server.handle({"method": "prompts/list", "id": 2})["prompts"][0]["name"], "live_mode")
        self.assertIn("live_start", server.handle({"method": "prompts/get", "id": 3, "params": {"name": "live_mode"}})["messages"][0]["content"]["text"])
    def test_live_turn_uses_buffer(self):
        server.BUF.extend([(1.0, "camera", b"a"), (2.0, "camera", b"b"), (3.0, "camera", b"c")])
        with mock.patch.object(server, "t_listen", lambda a: [{"type": "text", "text": "Heard: what is this"}]):
            out = server.t_live_turn({"frames": 2})
        self.assertEqual(out[0]["text"], "Heard: what is this")
        self.assertEqual([c["type"] for c in out].count("image"), 2); self.assertIn("speak", out[-1]["text"])
    def test_live_turn_no_buffer_captures_and_survives_stt_failure(self):
        def boom(a): raise RuntimeError("no whisper")
        with mock.patch.object(server, "t_listen", boom), mock.patch.object(server, "jpeg_from_camera", lambda: b"\xff\xd8x"):
            out = server.t_live_turn({})
        self.assertIn("Could not listen", out[0]["text"]); self.assertEqual([c["type"] for c in out].count("image"), 1)
    def test_start_stop(self):
        with mock.patch.object(server, "jpeg_from_camera", lambda: b"x"):
            r = server.t_live_start({"interval_seconds": 60}); self.assertTrue(server.LIVE["on"]); self.assertIn("live_turn", r[-1]["text"])
            server.t_live_stop({})
        self.assertFalse(server.LIVE["on"]); self.assertIsNone(server.WATCH["stop"])

if __name__ == "__main__":
    unittest.main(verbosity=1)
