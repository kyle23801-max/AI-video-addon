"""Unit tests for the one-step live start, tool trimming and optional voice (mocked capture; runs on CI). Usage: python3 test/oneset_test.py"""
import sys, os, json, tempfile, unittest, importlib
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from claude_live_cam import server

JPEG = b"\xff\xd8" + b"x" * 1000

def call(name, args=None):
    return server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}})

class OneStep(unittest.TestCase):
    def setUp(self):
        self.cfg = os.path.join(tempfile.mkdtemp(), "c.json")
        self.p = [mock.patch.object(server, "CONFIG", self.cfg), mock.patch.object(server, "jpeg_from_camera", lambda: JPEG),
                  mock.patch.object(server, "jpeg_from_screen", lambda: JPEG)]
        for p in self.p: p.start()
        server.LIVE.update(on=False, source="camera")
    def tearDown(self):
        server.t_watch_stop({})
        for p in self.p: p.stop()

    def names(self, **env):
        with mock.patch.object(server, "VOICE", env.get("voice", False)), mock.patch.object(server, "ADVANCED", env.get("adv", False)):
            return sorted(t["name"] for t in server.handle({"method": "tools/list", "id": 1})["tools"])
    def test_default_list_is_short_and_sight_only(self):
        self.assertEqual(self.names(), ["history", "list_devices", "look", "start_live", "stop_live"])
    def test_voice_is_opt_in(self):
        n = self.names(voice=True); self.assertIn("speak", n); self.assertIn("listen", n); self.assertIn("live_turn", n)
        self.assertNotIn("speak", self.names())
    def test_advanced_lists_old_sight_tools(self):
        n = self.names(adv=True); self.assertIn("look_camera", n); self.assertNotIn("speak", n)
    def test_old_tools_still_callable_when_unlisted(self):
        r = call("look_screen"); self.assertFalse(r.get("isError")); self.assertEqual(r["content"][1]["type"], "image")
    def test_start_live_asks_when_no_choice(self):
        r = call("start_live"); self.assertIn("camera or your screen", r["content"][0]["text"]); self.assertFalse(server.LIVE["on"])
        self.assertFalse(os.path.exists(self.cfg))
    def test_start_live_with_choice_remembers_it(self):
        r = call("start_live", {"source": "screen"})["content"]
        self.assertTrue(server.LIVE["on"]); self.assertEqual(r[1]["type"], "text"); self.assertEqual(r[2]["type"], "image")
        self.assertIn("EVERY user message", r[-1]["text"]); self.assertEqual(json.load(open(self.cfg)), {"source": "screen"})
        call("stop_live"); r2 = call("start_live")["content"]
        self.assertIn("screen", r2[0]["text"]); self.assertTrue(server.LIVE["on"])
    def test_rules_say_no_server_voice_unless_enabled(self):
        r = call("start_live", {"source": "camera"})["content"][-1]["text"]
        self.assertIn("own voice", r); self.assertNotIn("live_turn", r)
    def test_look_returns_newest_frame_and_reminder(self):
        call("start_live", {"source": "camera"})
        c = call("look")["content"]; self.assertEqual(c[1]["type"], "image"); self.assertIn("look` again", c[-1]["text"])
    def test_look_works_without_live_mode(self):
        c = call("look", {"source": "screen"})["content"]; self.assertEqual(c[1]["type"], "image")
    def test_capture_failure_is_well_formed(self):
        with mock.patch.object(server, "jpeg_from_camera", side_effect=RuntimeError("no cam")):
            r = call("look"); self.assertTrue(r["isError"]); self.assertIn("no cam", r["content"][0]["text"])
    def test_stop_live_clears(self):
        call("start_live", {"source": "camera"}); call("stop_live")
        self.assertFalse(server.LIVE["on"]); self.assertIn("No frames", call("history")["content"][0]["text"])
    def test_prompt_live_with_and_without_argument(self):
        pl = server.handle({"method": "prompts/list", "id": 1})["prompts"]
        self.assertEqual([p["name"] for p in pl], ["live", "live_mode"]); self.assertEqual(pl[0]["arguments"][0]["name"], "source")
        t = server.handle({"method": "prompts/get", "id": 1, "params": {"name": "live"}})["messages"][0]["content"]["text"]
        self.assertIn("ask me once", t); self.assertNotIn("My choice", t)
        t = server.handle({"method": "prompts/get", "id": 1, "params": {"name": "live", "arguments": {"source": "screen"}}})["messages"][0]["content"]["text"]
        self.assertIn("source=screen", t)
    def test_bad_saved_choice_ignored(self):
        open(self.cfg, "w").write('{"source":"toaster"}'); self.assertIsNone(server.load_source())

if __name__ == "__main__":
    unittest.main(verbosity=1)
