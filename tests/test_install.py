import json
from pathlib import Path
import tempfile
import unittest
import install
import register


class InstallTests(unittest.TestCase):
    def test_runtime_and_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "app"
            install.copy_runtime(install.SOURCE, target)
            self.assertTrue((target / install.MARKER).is_file())
            self.assertTrue((target / "extension" / "manifest.json").is_file())
            for unwanted in ("README.md", "tests", "install.py", "REGISTER.bat", "__pycache__", "native_host.json"):
                self.assertFalse((target / unwanted).exists(), unwanted)
            (target / "settings.json").write_text('{"discord_client":"phoenix"}', encoding="utf-8")
            (target / "SavageCloud.log").write_text("existing", encoding="utf-8")
            (target / "weekly_artists.json").write_text('{"2026-12-21":{"radik":3}}', encoding="utf-8")
            install.copy_runtime(install.SOURCE, target)
            self.assertEqual(json.loads((target / "weekly_artists.json").read_text()), {"2026-12-21":{"radik":3}})
            self.assertEqual(json.loads((target / "settings.json").read_text())["discord_client"], "phoenix")
            self.assertEqual((target / "SavageCloud.log").read_text(), "existing")
            self.assertEqual(list(Path(tmp).glob("SavageCloud-setup-*")), [])
            for _, manifest, _ in register.manifests(target):
                self.assertEqual(Path(manifest["path"]), target / "native-host.bat")

    def test_nonempty_unmanaged_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "app"
            target.mkdir()
            (target / "personal.txt").write_text("keep")
            with self.assertRaises(OSError):
                install.copy_runtime(install.SOURCE, target)
            self.assertEqual((target / "personal.txt").read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
