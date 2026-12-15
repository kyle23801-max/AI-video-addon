"""Tests for --selftest (mocked: no camera/mic needed, so it runs on CI). Usage: python3 test/selftest_test.py"""
import sys, os, io, json, unittest, contextlib
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from claude_live_cam import server, selftest, platform_io as pio

JPEG = b"\xff\xd8" + b"x" * 1000

def run(argv, **patches):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = selftest.run(argv)
    return code, out.getvalue()

class SelfTest(unittest.TestCase):
    def test_all_pass(self):
        with mock.patch.object(selftest, "check_ffmpeg", lambda: "ffmpeg x"), mock.patch.object(server, "jpeg_from_camera", lambda: JPEG), \
             mock.patch.object(server, "jpeg_from_screen", lambda: JPEG), mock.patch.object(selftest, "check_mic", lambda: "ok"), \
             mock.patch.object(selftest, "check_speaker", lambda speak=False: "ok"), mock.patch.object(selftest, "check_stt", lambda: "ok"):
            code, out = run(["--voice"])
        self.assertEqual(code, 0); self.assertEqual(out.count("[PASS]"), 6)
    def test_default_skips_voice_checks(self):
        with mock.patch.object(selftest, "check_ffmpeg", lambda: "ok"), mock.patch.object(server, "jpeg_from_camera", lambda: JPEG), mock.patch.object(server, "jpeg_from_screen", lambda: JPEG):
            code, out = run([])
        self.assertEqual(code, 0); self.assertEqual(out.count("[PASS]"), 3); self.assertIn("[SKIP] voice", out); self.assertNotIn("microphone", out)
    def test_camera_failure_gives_hint_and_exit_1(self):
        def boom(): raise RuntimeError(pio.camera_error("linux", "x"))
        with mock.patch.object(selftest, "check_ffmpeg", lambda: "ok"), mock.patch.object(server, "jpeg_from_camera", boom), \
             mock.patch.object(server, "jpeg_from_screen", lambda: JPEG), mock.patch.object(selftest, "check_mic", lambda: "ok"), \
             mock.patch.object(selftest, "check_speaker", lambda speak=False: "ok"):
            code, out = run(["--voice"])
        self.assertEqual(code, 1); self.assertIn("[FAIL] camera", out); self.assertIn("video", out)
    def test_missing_ffmpeg_skips_capture_checks(self):
        def nof(): raise RuntimeError("ffmpeg not found. Install it: x")
        with mock.patch.object(selftest, "check_ffmpeg", nof), mock.patch.object(selftest, "check_speaker", lambda speak=False: "ok"):
            code, out = run([])
        self.assertEqual(code, 1); self.assertIn("[FAIL] ffmpeg", out); self.assertIn("[SKIP] camera", out)
    def test_non_jpeg_is_failure(self):
        with mock.patch.object(server, "jpeg_from_camera", lambda: b"nope"):
            with self.assertRaises(RuntimeError): selftest.check_camera()
    def test_json_and_skip_flags(self):
        with mock.patch.object(selftest, "check_ffmpeg", lambda: "ok"), mock.patch.object(server, "jpeg_from_screen", lambda: JPEG), \
             mock.patch.object(selftest, "check_speaker", lambda speak=False: "ok"), mock.patch.object(selftest, "check_stt", lambda: "ok"):
            code, out = run(["--json", "--voice", "--no-camera", "--no-mic"])
        names = [r["check"] for r in json.loads(out)]
        self.assertEqual(code, 0); self.assertNotIn("camera", names); self.assertNotIn("microphone", names)
    def test_speaker_missing_engine(self):
        with mock.patch.object(server, "PLAT", "linux"), mock.patch.object(pio, "which", lambda n: None):
            with self.assertRaises(pio.ToolMissing): selftest.check_speaker()
    def test_cli_flags(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): server.main(["--version"])
        self.assertIn(server.__version__, out.getvalue())

if __name__ == "__main__":
    unittest.main(verbosity=1)
