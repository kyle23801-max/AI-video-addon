"""Tests the Codex backend's command construction and reply handling with a fake `codex` (no network, no real Codex).
Usage: python3 test/codex_backend_test.py"""
import sys, os, unittest, base64, subprocess
from unittest import mock
os.environ["CLC_NOVENV"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import server

FRAME = {"label": "camera, now", "data": base64.b64encode(b"\xff\xd8fake").decode()}

class Cmd(unittest.TestCase):
    def test_images_comma_joined_and_no_positional(self):
        c = server.build_codex_cmd("/d", ["/d/a.jpg", "/d/b.jpg"], "/d/o")
        self.assertEqual(c[1], "exec"); self.assertIn("read-only", c)
        self.assertEqual(c[c.index("--image") + 1], "/d/a.jpg,/d/b.jpg")
        self.assertEqual(c[-2], "--image")  # image list must stay last-but-one: prompt goes on stdin, never positional
    def test_no_images(self):
        self.assertNotIn("--image", server.build_codex_cmd("/d", [], "/d/o"))

class Run(unittest.TestCase):
    def go(self, rc, reply, stderr=""):
        out = []
        def fake(cmd, input=None, **kw):
            if reply is not None: open(cmd[cmd.index("-o") + 1], "w").write(reply)
            self.assertIn("User says: hi", input); self.assertIn("Image 1: camera, now", input)
            for p in cmd[cmd.index("--image") + 1].split(","): self.assertTrue(os.path.exists(p))
            return subprocess.CompletedProcess(cmd, rc, "", stderr)
        with mock.patch("subprocess.run", fake): server.run_codex(out.append, [], [FRAME], "hi", "")
        return out
    def test_ok(self): self.assertEqual(self.go(0, "A red wall."), [{"t": "A red wall."}, {"done": True}])
    def test_fail(self): self.assertIn("codex failed", self.go(1, None, "not logged in")[0]["error"])
    def test_empty(self): self.assertIn("returned nothing", self.go(0, "")[0]["error"])
    def test_timeout(self):
        out = []
        with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("codex", 1)): server.run_codex(out.append, [], [], "hi", "")
        self.assertIn("timed out", out[0]["error"])

if __name__ == "__main__": unittest.main()
