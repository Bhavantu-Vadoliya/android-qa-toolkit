"""Exercise the CLI in a subprocess with a synthetic ADB executable."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(os.name == "posix", "synthetic executable uses POSIX shell")
class IntegrationTests(unittest.TestCase):
    def test_subprocess_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fake = folder / "adb"
            fake.write_text(
                '#!/bin/sh\n'
                'if [ "$1" != "-s" ] || [ "$2" != "fake-serial" ]; then exit 90; fi\n'
                'shift 2\n'
                'case "$*" in\n'
                '  "get-state") printf "device\\n" ;;\n'
                '  "shell pm path com.example.app") printf "package:/private/base.apk\\n" ;;\n'
                '  "shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.example.app/.MainActivity")\n'
                '    printf "Status: ok\\nActivity: com.example.app/.MainActivity\\n" ;;\n'
                '  *) exit 91 ;;\n'
                'esac\n',
                encoding="utf-8",
            )
            fake.chmod(0o700)
            report = folder / "report.json"
            env = {**os.environ, "PATH": str(folder) + os.pathsep + os.environ.get("PATH", "")}
            command = [sys.executable, "-m", "android_qa", "com.example.app", "--serial",
                       "fake-serial", "--launch", ".MainActivity", "--output", str(report)]
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload, json.loads(report.read_text()))
            self.assertEqual([c["name"] for c in payload["checks"]], ["device", "installation", "launch"])
            self.assertTrue(payload["passed"])
            self.assertNotIn("fake-serial", result.stdout)
            self.assertNotIn("/private/", result.stdout)


    def test_implicit_serial_is_pinned_in_real_subprocess_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fake = folder / "adb"
            fake.write_text(
                '#!/bin/sh\n'
                'case "$*" in\n'
                '  "get-serialno") printf "private-device\\n" ;;\n'
                '  "-s private-device get-state") printf "device\\n" ;;\n'
                '  "-s private-device shell pm path com.example.app") printf "package:/private/base.apk\\n" ;;\n'
                '  *) exit 91 ;;\n'
                'esac\n', encoding="utf-8")
            fake.chmod(0o700)
            env = {**os.environ, "PATH": str(folder) + os.pathsep + os.environ.get("PATH", "")}
            completed = subprocess.run([sys.executable, "-m", "android_qa", "com.example.app"],
                                       env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(json.loads(completed.stdout)["passed"])
            self.assertNotIn("private-device", completed.stdout)
            self.assertNotIn("/private/", completed.stdout)


if __name__ == "__main__":
    unittest.main()
