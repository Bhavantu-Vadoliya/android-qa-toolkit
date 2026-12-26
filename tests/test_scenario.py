import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from android_qa.cli import main, run_scenario
from android_qa.scenario import MAX_BYTES, load_scenario, parse_scenario


def config(*steps):
    return {"schema_version": 1, "package": "com.example.app",
            "steps": [{"check": "installation"}, *steps]}


def launch(activity=".MainActivity"):
    return {"check": "launch", "activity": activity}


def result(code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


DEVICE = result(stdout="device\n")
INSTALLED = result(stdout="package:/private/base.apk\n")
STARTED = result(stdout="Status: ok\nActivity: com.example.app/.MainActivity\n")


class ScenarioTests(unittest.TestCase):
    def test_valid_sequence(self):
        runner = Mock(side_effect=[DEVICE, INSTALLED, STARTED, STARTED])
        scenario = parse_scenario(config(launch(), launch(".SettingsActivity")))
        checks = run_scenario(scenario, "my-device", runner, allow_launch=True)
        self.assertEqual([check.status for check in checks], ["pass"] * 4)
        self.assertEqual([call.args[0][-1] for call in runner.call_args_list[2:]],
                         ["com.example.app/.MainActivity", "com.example.app/.SettingsActivity"])

    def test_consent_required_before_any_adb_calls(self):
        scenario = parse_scenario(config(launch()))
        for consent, serial in [(False, "device"), (True, None), (False, None)]:
            runner = Mock()
            with self.assertRaisesRegex(ValueError, "require both"):
                run_scenario(scenario, serial, runner, allow_launch=consent)
            runner.assert_not_called()

    def test_read_only_does_not_require_consent(self):
        runner = Mock(side_effect=[result(stdout="device-id"), DEVICE, INSTALLED])
        checks = run_scenario(parse_scenario(config()), runner=runner)
        self.assertEqual([check.status for check in checks], ["pass", "pass"])

    def test_failure_skips_remaining_steps(self):
        runner = Mock(side_effect=[DEVICE, INSTALLED, result(stdout="Error type 3")])
        scenario = parse_scenario(config(launch(), launch(".SettingsActivity")))
        checks = run_scenario(scenario, "device", runner, allow_launch=True)
        self.assertEqual([check.status for check in checks], ["pass", "pass", "fail", "skip"])
        self.assertEqual(runner.call_count, 3)

    def test_device_failure_skips_all_configured_steps(self):
        runner = Mock(return_value=result(1))
        checks = run_scenario(parse_scenario(config(launch())), "device", runner, allow_launch=True)
        self.assertEqual([check.status for check in checks], ["fail", "skip", "skip"])
        self.assertEqual(runner.call_count, 1)

    def test_rejects_malformed_schema(self):
        for invalid in [
            None, [], {}, {**config(), "schema_version": True}, {**config(), "schema_version": 2},
            {**config(), "package": "com.example;id"}, {**config(), "package": "com." + "a" * 256},
            {**config(), "steps": []}, {**config(), "steps": [launch()]},
            {**config(), "steps": [{"check": "installation", "extra": True}]},
            config({"check": "shell", "command": "id"}), config(launch(".Main;id")),
            config(launch(".Main$HOME")), config(launch(None)), config(launch("other.app/.Main")),
            config(*([launch()] * 10)), {**config(), "serial": "not-allowed"},
            config({"check": "installation"}),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_scenario(invalid)

    def test_file_validation(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "scenario.json"
            for payload in [
                b'{"schema_version":1,"schema_version":1,"package":"com.example.app","steps":[{"check":"installation"}]}',
                b"{", b"\xff", b" " * (MAX_BYTES + 1), b"[" * 2000,
            ]:
                path.write_bytes(payload)
                with self.assertRaises(ValueError):
                    load_scenario(path)
            path.write_text(json.dumps(config()))
            self.assertEqual(load_scenario(path).package, "com.example.app")
            with self.assertRaises(ValueError):
                load_scenario(Path(root) / "missing.json")

    def test_cli_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "smoke.json"
            path.write_text(json.dumps(config(launch(), launch(".SettingsActivity"))))
            for fmt in ["json", "markdown"]:
                runner = Mock(side_effect=[DEVICE, INSTALLED, result(stdout="Error type 3\nprivate diagnostic")])
                out = io.StringIO()
                code = main(["--scenario", str(path), "--serial", "private-serial",
                             "--allow-launch", "--format", fmt], runner=runner, out=out)
                self.assertEqual(code, 1)
                report = out.getvalue()
                for sensitive in ["private-serial", "private diagnostic", "/private/", ".SettingsActivity"]:
                    self.assertNotIn(sensitive, report)
                if fmt == "json":
                    data = json.loads(report)
                    self.assertEqual(data["summary"], {"pass": 2, "fail": 1, "error": 0, "skip": 1})
                    self.assertEqual([step["step"] for step in data["checks"]], [1, 2, 3, 4])
                    self.assertFalse(data["passed"])
                else:
                    self.assertIn("NOT PASSED", report)
                    self.assertIn("4. launch — SKIP", report)
                    self.assertIn("Next step:", report)

    def test_cli_invalid_config_never_runs_adb(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "smoke.json"
            path.write_text(json.dumps(config(launch())))
            for args in [
                ["--scenario", str(path)],
                ["--scenario", str(path), "--allow-launch"],
                ["--scenario", str(path), "--serial", "device"],
                ["com.example.app", "--scenario", str(path)],
                ["--scenario", str(path), "--launch", ".Main"],
                ["com.example.app", "--allow-launch"],
            ]:
                runner = Mock()
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    main(args, runner=runner)
                self.assertEqual(exc.exception.code, 2)
                runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
