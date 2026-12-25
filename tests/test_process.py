import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from android_qa.cli import AdbError, check_process, main, run_scenario
from android_qa.scenario import parse_scenario


def result(code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class ProcessTests(unittest.TestCase):
    def test_same_pid_across_samples_and_no_pid_disclosure(self):
        runner = Mock(side_effect=[result(stdout="12341 12342"), result(stdout="12342 12343"), result(stdout="12342")])
        sleeper = Mock()
        check = check_process("com.example.app", "device", runner, samples=3, sleeper=sleeper)
        self.assertEqual(check.status, "pass")
        self.assertEqual(sleeper.call_count, 2)
        self.assertNotIn("12342", str(check))
        runner.assert_called_with(["shell", "pidof", "com.example.app"], serial="device", timeout=10)

    def test_replaced_pid_and_missing_pid(self):
        for replies in [[result(stdout="100"), result(stdout="101")],
                        [result(stdout="100"), result(1)]]:
            runner = Mock(side_effect=replies)
            self.assertEqual(check_process("com.example.app", "device", runner, samples=2, sleeper=Mock()).status, "fail")

    def test_ambiguous_and_unsupported(self):
        for reply in [result(127, stderr="pidof not found"), result(stdout="not a PID"),
                      result(stdout="0"), result(stdout=""), result(stdout="99999999999999999"),
                      result(stdout="12", stderr="private error"), AdbError("ADB timed out.")]:
            with self.subTest(reply=reply):
                check = check_process("com.example.app", "device", Mock(side_effect=[reply]))
                self.assertEqual(check.status, "error")
                self.assertNotIn("private error", str(check))

    def test_invalid_parameters_no_calls(self):
        runner = Mock()
        for package, serial, samples in [("com.example;id","device",1), ("com.example.app",None,1),
                                          ("com.example.app","device",True), ("com.example.app","device",6)]:
            with self.assertRaises(ValueError):
                check_process(package, serial, runner, samples=samples)
        runner.assert_not_called()

    def test_scenario_process_failure_skips_later_launch(self):
        scenario = parse_scenario({"schema_version":1,"package":"com.example.app","steps":[
            {"check":"installation"},{"check":"process","samples":2},{"check":"launch","activity":".Main"}]})
        runner = Mock(side_effect=[result(stdout="device"), result(stdout="package:/x"), result(1)])
        checks = run_scenario(scenario,"device",runner,allow_launch=True,sleeper=Mock())
        self.assertEqual([c.status for c in checks], ["pass","pass","fail","skip"])
        self.assertEqual(runner.call_count,3)

    def test_scenario_process_requires_explicit_target(self):
        scenario = parse_scenario({"schema_version":1,"package":"com.example.app","steps":[
            {"check":"installation"},{"check":"process","samples":1}]})
        runner=Mock()
        with self.assertRaises(ValueError):
            run_scenario(scenario,runner=runner)
        runner.assert_not_called()

    def test_invalid_scenario_samples(self):
        for samples in [0,6,True,"2",None,2.5]:
            with self.assertRaises(ValueError):
                parse_scenario({"schema_version":1,"package":"com.example.app","steps":[
                    {"check":"installation"},{"check":"process","samples":samples}]})

    def test_cli_process_report(self):
        runner=Mock(side_effect=[result(stdout="device"),result(stdout="package:/x"),result(stdout="12345")])
        output=io.StringIO()
        self.assertEqual(main(["com.example.app","--serial","private-device","--process-samples","1"],
                              runner=runner,out=output),0)
        self.assertEqual(json.loads(output.getvalue())["checks"][-1]["name"],"process")
        self.assertNotIn("12345",output.getvalue())

    def test_output_exists_no_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"report.json"
            path.write_text("original")
            runner=Mock()
            self.assertEqual(main(["com.example.app","--serial","d","--launch",".Main","--output",str(path)],
                                  runner=runner,err=io.StringIO()),2)
            runner.assert_not_called()
            self.assertEqual(path.read_text(),"original")

    def test_missing_serial_cli_no_adb(self):
        runner=Mock()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            main(["com.example.app","--process-samples","3"],runner=runner)
        self.assertEqual(exc.exception.code,2)
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
