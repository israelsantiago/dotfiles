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

    def test_v091_pin_and_adapter_digests(self):
        self.assertEqual(a.PIN,"v0.9.1")
        self.assertEqual(a.BINARY_SHA,"d5c3e9670803b07993181b6062360dc279099e2353931a8edf6722591197b36f")
        self.assertEqual(a.PACKAGE_SHA,"1e0b886a5b77a758a4352ff16e666b9645c2c7ea95657680bc2034ac93f3bd95")
        self.assertEqual(a.ASSETS, {
            "session_hook.py":"1e16aae371443f13d870b6193d6e8267828839ab91a0f5bbc4e6c8d731777703",
            "post-boot-restore.sh":"d473bd70c3a6d59aa7a2cc4f89338307460af610581da028e4f6f7ef3fd756c0",
            "ENCORE-LICENSE.txt":"de967f49700b8f4638a3c71e9ecc140454784724401ad1238c158ca23db2b1bb",
        })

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
            with self.assertRaisesRegex(RuntimeError,"MANIFEST_DIFFERS_FROM_PINNED_RENDER"):
                a.verify_manifest(dict(manifest,version="v0.8.0"),expected)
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
