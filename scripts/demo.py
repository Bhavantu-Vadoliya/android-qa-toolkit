"""Run a deterministic synthetic demo without connecting to an Android device."""
from pathlib import Path
from subprocess import CompletedProcess
import sys

# Permit running directly from a source checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from android_qa.cli import build_report, markdown_report, run_scenario
from android_qa.scenario import parse_scenario


def simulated_adb(args, *, serial=None, timeout=10):
    responses = {
        ("get-state",): "device",
        ("shell", "pm", "path", "com.example.app"): "package:/synthetic/base.apk",
        ("shell", "am", "start", "-W", "-a", "android.intent.action.MAIN",
         "-c", "android.intent.category.LAUNCHER", "-n", "com.example.app/.MainActivity"):
            "Status: ok\nActivity: com.example.app/.MainActivity",
        ("shell", "pidof", "com.example.app"): "10001",
    }
    if tuple(args) not in responses:
        raise AssertionError("Unexpected synthetic command.")
    return CompletedProcess(args, 0, responses[tuple(args)], "")


def main():
    scenario = parse_scenario({"schema_version": 1, "package": "com.example.app", "steps": [
        {"check": "installation"}, {"check": "launch", "activity": ".MainActivity"},
        {"check": "process", "samples": 3}]})
    checks = run_scenario(scenario, "synthetic-only", simulated_adb, allow_launch=True, sleeper=lambda _: None)
    report = build_report(scenario.package, checks)
    print("> Synthetic demo only: no ADB command or real-device test was performed.\n")
    print(markdown_report(report), end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
