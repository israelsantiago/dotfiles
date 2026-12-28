"""Offline tests; never connect to the graphical session."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit as a

class AuditTests(unittest.TestCase):
    def test_assets(self):
        a.asset_check()

    def test_render_paths(self):
        home=Path("/home/example")
        expected=a.render(home,home/".config",home/".local/state",home/".config/noctalia")
        self.assertEqual(len(expected),8)
        self.assertEqual(expected[home/".local/bin/encore"],a.BINARY_SHA)
        self.assertEqual(expected[home/".local/lib/encore-ubuntu/session_hook.py"],a.ASSETS["session_hook.py"])

    def test_unsafe_path(self):
        with self.assertRaises(RuntimeError):
            a.render(Path("/home/unsafe name"),Path("/config"),Path("/state"),Path("/noc"))

    def test_manifest_and_file_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture"
            p.write_bytes(b"good")
            expected={p:a.sha(b"good")}
            manifest={"version":a.PIN,"files":{str(p):expected[p]}}
            a.verify_manifest(manifest,expected)
            p.write_bytes(b"bad")
            with self.assertRaises(RuntimeError):
                a.verify_manifest(manifest,expected)
            with self.assertRaises(RuntimeError):
                a.verify_manifest(dict(manifest,version="v0.0.0"),expected)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture"
            p.write_bytes(b"good")
            q=p.with_name("link")
            q.symlink_to(p)
            with self.assertRaises(RuntimeError):
                a.read(q)

if __name__=="__main__":
    unittest.main()
