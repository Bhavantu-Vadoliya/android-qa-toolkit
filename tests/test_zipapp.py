import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from android_qa import __version__

ROOT = Path(__file__).resolve().parents[1]


class ZipAppTests(unittest.TestCase):
    def test_build_is_reproducible_and_runs_outside_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            paths = [folder / "first.pyz", folder / "second.pyz"]
            for target in paths:
                subprocess.run([sys.executable, str(ROOT / "scripts" / "build_zipapp.py"),
                                "--output", str(target)], check=True, capture_output=True, timeout=15)
            self.assertEqual(paths[0].read_bytes(), paths[1].read_bytes())
            with ZipFile(paths[0]) as archive:
                self.assertIsNone(archive.testzip())
                self.assertNotIn("SPRINT.md", archive.namelist())
                self.assertTrue(all(name == "__main__.py" or name.startswith("android_qa/") for name in archive.namelist()))
            result = subprocess.run([sys.executable, str(paths[0]), "--version"],
                                    cwd=folder, check=True, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.stdout.strip(), __version__)
            result = subprocess.run([sys.executable, str(paths[0]), "--help"],
                                    cwd=folder, check=True, capture_output=True, text=True, timeout=15)
            self.assertIn("--scenario", result.stdout)
