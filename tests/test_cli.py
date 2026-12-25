import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from android_qa.cli import AdbError, adb, main, smoke


def result(code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class SmokeTests(unittest.TestCase):
    def test_installed_and_private_report(self):
        runner = Mock(side_effect=[result(stdout="device\n"),
                                   result(stdout="package:/data/app/private.apk\n")])
        out = io.StringIO()
        self.assertEqual(main(["com.example.app", "--serial", "private-serial"],
                              runner=runner, out=out), 0)
        self.assertTrue(json.loads(out.getvalue())["passed"])
        self.assertNotIn("private-serial", out.getvalue())
        self.assertNotIn("/data/app", out.getvalue())
        runner.assert_any_call(["shell", "pm", "path", "com.example.app"],
                               serial="private-serial")

    def test_unavailable_device_short_circuits(self):
        runner = Mock(return_value=result(1, stderr="private serial"))
        checks = smoke("com.example.app", runner=runner)
        self.assertEqual(checks[0].status, "fail")
        self.assertEqual(runner.call_count, 1)
        self.assertNotIn("private serial", str(checks))

    def test_missing_package(self):
        runner = Mock(side_effect=[result(stdout="device"), result(1)])
        self.assertEqual(smoke("com.example.app", runner=runner)[-1].status, "fail")

    def test_package_manager_error(self):
        runner = Mock(side_effect=[result(stdout="device"), result(1, stderr="private error")])
        self.assertEqual(smoke("com.example.app", runner=runner)[-1].status, "error")

    def test_invalid_package_rejected_before_adb(self):
        runner = Mock()
        with self.assertRaises(ValueError):
            smoke("com.example; rm", runner=runner)
        runner.assert_not_called()

    def test_timeout_safe_error(self):
        with patch("android_qa.cli.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("adb", 10)):
            with self.assertRaisesRegex(AdbError, "timeout"):
                adb(["get-state"])

    def test_adb_not_installed(self):
        with patch("android_qa.cli.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(AdbError, "not installed"):
                adb(["get-state"])

    def test_report_does_not_overwrite(self):
        runner = Mock(side_effect=[result(stdout="device"), result(stdout="package:/x"),
                                   result(stdout="device"), result(stdout="package:/x")])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_text("original")
            self.assertEqual(main(["com.example.app", "--output", str(path)],
                                  runner=runner, out=io.StringIO(), err=io.StringIO()), 2)
            self.assertEqual(path.read_text(), "original")
            fresh = Path(tmp) / "new.json"
            self.assertEqual(main(["com.example.app", "--output", str(fresh)],
                                  runner=runner, out=io.StringIO()), 0)
            self.assertTrue(json.loads(fresh.read_text())["passed"])


if __name__ == "__main__":
    unittest.main()
