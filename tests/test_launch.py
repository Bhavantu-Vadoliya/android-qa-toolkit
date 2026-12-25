import io
import json
import subprocess
import unittest
from unittest.mock import Mock

from android_qa.cli import AdbError, main, smoke


def result(code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


def ready(launch):
    return Mock(side_effect=[result(stdout="device\n"), result(stdout="package:/private/base.apk\n"), launch])


class LaunchTests(unittest.TestCase):
    def launch(self, launch):
        runner = ready(launch)
        checks = smoke("com.example.app", "test-serial", runner, activity=".MainActivity")
        return checks[-1], runner

    def test_launch_success_and_explicit_target(self):
        check, runner = self.launch(result(stdout="Status: ok\nActivity: com.example.app/.MainActivity\n"))
        self.assertEqual(check.status, "pass")
        runner.assert_called_with(["shell", "am", "start", "-W", "-a",
                                   "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
                                   "-n", "com.example.app/.MainActivity"],
                                  serial="test-serial", timeout=25)

    def test_launch_is_opt_in(self):
        runner = Mock(side_effect=[result(stdout="device"), result(stdout="package:/x")])
        self.assertEqual(len(smoke("com.example.app", "test-serial", runner)), 2)
        self.assertEqual(runner.call_count, 2)

    def test_no_serial_or_shell_injection(self):
        runner = Mock()
        for serial, activity in [(None, ".MainActivity"), ("test", ".Main$HOME"),
                                 ("test", ".Main;id"), ("test", "another.app/.Activity"),
                                 ("test", ".Main Activity")]:
            with self.subTest(activity=activity), self.assertRaises(ValueError):
                smoke("com.example.app", serial, runner, activity=activity)
        runner.assert_not_called()

    def test_installation_failure_skips_launch(self):
        runner = Mock(side_effect=[result(stdout="device"), result(1)])
        checks = smoke("com.example.app", "test", runner, activity=".MainActivity")
        self.assertEqual(checks[-1].status, "fail")
        self.assertEqual(runner.call_count, 2)

    def test_failed_and_unknown_results(self):
        examples = [
            (result(stdout="Error type 3\nsecret"), "fail"),
            (result(stderr="SecurityException: private message"), "fail"),
            (result(stdout="Status: timeout"), "fail"),
            (result(stdout="Status: ok\nActivity: other.app/.Main"), "fail"),
            (result(stdout="Status: ok\nActivity: com.example.app"), "fail"),
            (result(stdout="Status: ok"), "error"),
            (result(stdout="Status: ok\nStatus: timeout\nActivity: com.example.app/.Main"), "fail"),
            (result(1, stderr="private device error"), "error"),
            (result(stdout="Starting: Intent"), "error"),
            (AdbError("ADB did not respond before the timeout."), "error"),
        ]
        for case, expected in examples:
            with self.subTest(case=case):
                check, _ = self.launch(case)
                self.assertEqual(check.status, expected)
                self.assertNotIn("secret", str(check))
                self.assertNotIn("private", str(check))

    def test_existing_activity_is_not_cold_start(self):
        check, _ = self.launch(result(stdout="Status: ok\nActivity: com.example.app/.Main\n",
                                       stderr="Warning: Activity not started, its current task has been brought to the front"))
        self.assertEqual(check.status, "pass")
        self.assertIn("not a cold start", check.detail)

    def test_cli_report_privacy(self):
        runner = ready(result(stdout="Status: ok\nActivity: com.example.app/.Main\n"
                                     "Private diagnostic: private-data\n"))
        output = io.StringIO()
        code = main(["com.example.app", "--serial", "test-serial", "--launch", ".Main"],
                    runner=runner, out=output)
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(output.getvalue())["checks"]), 3)
        for raw in ("test-serial", "/private/base.apk", "private-data", ".Main"):
            self.assertNotIn(raw, output.getvalue())


if __name__ == "__main__":
    unittest.main()
