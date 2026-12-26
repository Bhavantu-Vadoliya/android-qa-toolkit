"""Regression tests for device selection and private ADB failure reporting."""
import io
import json
import subprocess
import unittest
from unittest.mock import Mock, call

from android_qa.cli import main, run_scenario, smoke
from android_qa.scenario import parse_scenario


def result(code=0, stdout='', stderr=''):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class DeviceSelectionTests(unittest.TestCase):
    def test_implicit_device_is_pinned_before_readiness_and_package_query(self):
        calls = []

        def runner(args, *, serial=None, timeout=10):
            calls.append((args, serial))
            if args == ['get-serialno'] and serial is None:
                return result(stdout='private-original\n')
            if args == ['get-state']:
                return result(stdout='device\n')
            # Simulate the default device changing after readiness was checked.
            if serial == 'private-original':
                return result(1, stderr='device private-original not found')
            return result(stdout='package:/another-device/base.apk')

        out = io.StringIO()
        self.assertEqual(main(['com.example.app'], runner=runner, out=out), 1)
        report = json.loads(out.getvalue())
        self.assertFalse(report['passed'])
        self.assertEqual(calls, [(['get-serialno'], None), (['get-state'], 'private-original'),
                                 (['shell', 'pm', 'path', 'com.example.app'], 'private-original')])
        self.assertNotIn('private-original', out.getvalue())
        self.assertNotIn('another-device', out.getvalue())

    def test_read_only_scenario_pins_selected_serial(self):
        runner = Mock(side_effect=[result(stdout='emulator-5554\n'), result(stdout='device'),
                                   result(stdout='package:/base.apk')])
        scenario = parse_scenario({'schema_version': 1, 'package': 'com.example.app',
                                   'steps': [{'check': 'installation'}]})
        self.assertEqual([c.status for c in run_scenario(scenario, runner=runner)], ['pass', 'pass'])
        self.assertEqual(runner.call_args_list, [call(['get-serialno'], serial=None),
                                               call(['get-state'], serial='emulator-5554'),
                                               call(['shell', 'pm', 'path', 'com.example.app'], serial='emulator-5554')])

    def test_ambiguous_or_invalid_selection_never_queries_packages(self):
        for response in [result(stdout=''), result(stdout='unknown\n'), result(stdout='a\nb\n'),
                         result(stdout='a b'), result(stdout='a\x00b'),
                         result(1, stderr='more than one device/emulator')]:
            with self.subTest(response=response):
                runner = Mock(return_value=response)
                checks = smoke('com.example.app', runner=runner)
                self.assertNotEqual(checks[0].status, 'pass')
                runner.assert_called_once_with(['get-serialno'], serial=None)

    def test_explicit_target_does_not_use_implicit_lookup(self):
        runner = Mock(side_effect=[result(stdout='device'), result(stdout='package:/base.apk')])
        self.assertEqual([c.status for c in smoke('com.example.app', 'explicit-device', runner)], ['pass', 'pass'])
        self.assertEqual(runner.call_args_list, [call(['get-state'], serial='explicit-device'),
                                               call(['shell', 'pm', 'path', 'com.example.app'], serial='explicit-device')])

    def test_known_connection_failures_are_actionable_and_redacted(self):
        for diagnostic, expected in [('error: device unauthorized. private serial', 'authorize'),
                                     ('error: device offline private serial', 'offline'),
                                     ('error: more than one device/emulator private serial', '--serial'),
                                     ('error: no devices/emulators found private serial', 'connect')]:
            with self.subTest(diagnostic=diagnostic):
                checks = smoke('com.example.app', runner=Mock(return_value=result(1, stderr=diagnostic)))
                self.assertEqual(checks[0].status, 'fail')
                self.assertIn(expected, (checks[0].detail + ' ' + checks[0].next_step).lower())
                self.assertNotIn('private serial', str(checks))


if __name__ == '__main__':
    unittest.main()
