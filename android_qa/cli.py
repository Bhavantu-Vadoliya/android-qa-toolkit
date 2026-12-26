"""Local ADB smoke checks; explicit opt-in required for an activity launch."""
import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import __version__
from .scenario import ACTIVITY, PACKAGE, load_scenario, parse_scenario


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str
    next_step: str = ""


class AdbError(Exception):
    """An actionable error without raw command output."""


def adb(args, *, serial=None, timeout=10):
    command = ["adb"]
    if serial:
        command += ["-s", serial]
    try:
        result = subprocess.run(command + list(args), capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise AdbError("ADB is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbError("ADB did not respond before the timeout.") from exc
    except OSError as exc:
        raise AdbError("ADB could not be started.") from exc
    return result


def launch_activity(package, activity, serial, runner=adb):
    """Attempt a normal activity start; never force-stop or clear app data."""
    if not PACKAGE.fullmatch(package) or not ACTIVITY.fullmatch(activity) or not serial:
        raise ValueError("Launch requires a valid package, activity class and explicit device serial.")
    component = package + "/" + activity
    try:
        result = runner(["shell", "am", "start", "-W", "-a", "android.intent.action.MAIN",
                         "-c", "android.intent.category.LAUNCHER", "-n", component],
                        serial=serial, timeout=25)
    except AdbError as exc:
        return Check("launch", "error", str(exc), "Check the test device; launch outcome is unknown.")
    combined = (result.stdout + "\n" + result.stderr).lower()
    if "securityexception" in combined or "permission denial" in combined:
        return Check("launch", "fail", "Android denied the activity launch.",
                     "Verify the activity is exported and the test device permits the launch.")
    if "error type 3" in combined or "does not exist" in combined or "unable to resolve intent" in combined:
        return Check("launch", "fail", "The requested activity could not be resolved.",
                     "Verify the package and activity class against the installed build manifest.")
    if "status: timeout" in combined:
        return Check("launch", "fail", "Android reported a launch timeout.",
                     "Reproduce on the test device and investigate startup responsiveness.")
    if result.returncode or any(line.strip().startswith(("error:", "exception"))
                                for line in combined.splitlines()):
        return Check("launch", "error", "The activity start command failed.",
                     "Check ADB connectivity and the selected activity.")
    statuses = [line.partition(":")[2].strip().lower() for line in result.stdout.splitlines()
                if line.strip().startswith("Status:")]
    activities = [line.partition(":")[2].strip() for line in result.stdout.splitlines()
                  if line.strip().startswith("Activity:")]
    if statuses != ["ok"] or len(activities) != 1:
        return Check("launch", "error", "No unambiguous activity launch result was returned.",
                     "Inspect the launch manually; the tool cannot confirm success.")
    if activities[0].partition("/")[0] != package or "/" not in activities[0]:
        return Check("launch", "fail", "Android reported an activity outside the requested package.",
                     "Check redirects and the selected activity.")
    if "warning: activity not started" in combined:
        return Check("launch", "pass", "Android reported an existing activity was reused; not a cold start.")
    return Check("launch", "pass", "Android reported a successful activity start; UI health is not verified.")


def _device_failure(result):
    """Classify common host-side failures without copying ADB diagnostics."""
    diagnostic = (result.stdout + "\n" + result.stderr).lower()
    if "unauthorized" in diagnostic:
        return Check("device", "fail", "ADB device is unauthorized.",
                     "Authorize USB debugging on the intended test device and retry.")
    if "offline" in diagnostic:
        return Check("device", "fail", "ADB device is offline.",
                     "Reconnect the intended test device and wait until ADB reports it ready.")
    if "more than one device" in diagnostic:
        return Check("device", "fail", "ADB found multiple devices.",
                     "Select the intended test device with --serial.")
    return Check("device", "fail", "No ready unambiguous ADB device.",
                 "Connect and authorize one test device, or pass --serial.")


def check_device(serial, runner):
    try:
        state = runner(["get-state"], serial=serial)
        if state.returncode or state.stdout.strip() != "device":
            return _device_failure(state)
        return Check("device", "pass", "ADB reports a ready device.")
    except AdbError as exc:
        return Check("device", "error", str(exc),
                     "Check your Platform Tools installation and device connection.")


def select_device(serial, runner):
    """Resolve the default target once, then pin all commands to its serial."""
    if not serial:
        try:
            selected = runner(["get-serialno"], serial=None)
        except AdbError as exc:
            return Check("device", "error", str(exc),
                         "Check your Platform Tools installation and device connection."), None
        if selected.returncode:
            return _device_failure(selected), None
        serial = selected.stdout.strip()
        # Never use ambiguous output as an ADB selector.
        if (not serial or serial.lower() == "unknown" or
                any(not 33 <= ord(ch) <= 126 for ch in serial)):
            return Check("device", "error", "ADB did not return an unambiguous device serial.",
                         "Select the intended test device explicitly with --serial."), None
    return check_device(serial, runner), serial


def check_installation(package, serial, runner):
    try:
        installed = runner(["shell", "pm", "path", package], serial=serial)
        if not installed.returncode and any(
            line.startswith("package:") and line[len("package:"):].strip()
            for line in installed.stdout.splitlines()
        ):
            return Check("installation", "pass", "Package installation confirmed.")
        if not installed.stdout.strip() and installed.returncode in (0, 1) and not installed.stderr.strip():
            return Check("installation", "fail", "Package installation not confirmed.",
                         "Install the intended build and verify its application ID and device profile.")
        return Check("installation", "error", "Package query did not complete successfully.",
                     "Check the connection and Android package manager.")
    except AdbError as exc:
        return Check("installation", "error", str(exc), "Reconnect and retry.")


def check_process(package, serial, runner=adb, *, samples=1, sleeper=time.sleep):
    """Sample an exact-name process without collecting or returning raw PIDs."""
    if not PACKAGE.fullmatch(package) or not serial or type(samples) is not int or not 1 <= samples <= 5:
        raise ValueError("Process checks require a valid package, explicit serial and 1–5 samples.")
    common_pids = None
    for index in range(samples):
        if index:
            sleeper(1)
        try:
            result = runner(["shell", "pidof", package], serial=serial, timeout=10)
        except AdbError as exc:
            return Check("process", "error", str(exc), "Reconnect the device and retry the process check.")
        stdout = result.stdout.strip()
        if result.returncode == 1 and not stdout and not result.stderr.strip():
            return Check("process", "fail", f"No exact-name process was observed at sample {index + 1}.",
                         "Open the intended test app and reproduce; process absence alone does not identify a crash.")
        parts = stdout.split()
        if (result.returncode or result.stderr.strip() or not parts or
                any(not part.isascii() or not part.isdecimal() or not 1 <= len(part) <= 10
                    or int(part) < 1 for part in parts)):
            return Check("process", "error", "Process query returned an unsupported or ambiguous result.",
                         "Check whether the device supports pidof and retry; no process conclusion was made.")
        observed = {int(part) for part in parts}
        common_pids = observed if common_pids is None else common_pids & observed
        if not common_pids:
            return Check("process", "fail", "No common exact-name process ID remained across the samples.",
                         "Investigate process replacement or lifecycle behavior; this is not proof of a crash.")
    return Check("process", "pass",
                 f"An exact-name process was observed across {samples} sample(s); continuous health is not verified.")


def smoke(package, serial=None, runner=adb, *, activity=None, process_samples=None, sleeper=time.sleep):
    if not PACKAGE.fullmatch(package):
        raise ValueError("Provide a valid Android application ID.")
    if activity is not None and (not serial or not ACTIVITY.fullmatch(activity)):
        raise ValueError("Launch requires a valid activity class and explicit device serial.")
    if process_samples is not None and (not serial or type(process_samples) is not int or not 1 <= process_samples <= 5):
        raise ValueError("Process checks require --serial and 1–5 samples.")
    device_check, serial = select_device(serial, runner)
    checks = [device_check]
    if checks[-1].status != "pass":
        return checks
    checks.append(check_installation(package, serial, runner))
    if activity is not None and checks[-1].status == "pass":
        checks.append(launch_activity(package, activity, serial, runner))
    if process_samples is not None and checks[-1].status == "pass":
        checks.append(check_process(package, serial, runner, samples=process_samples, sleeper=sleeper))
    return checks


def run_scenario(scenario, serial=None, runner=adb, *, allow_launch=False, sleeper=time.sleep):
    # Revalidate even when invoked directly rather than through the CLI.
    scenario = parse_scenario({"schema_version": 1, "package": scenario.package,
                               "steps": [{"check": step.check, **({"activity": step.activity}
                                          if step.activity is not None else {}),
                                          **({"samples": step.samples} if step.samples is not None else {})}
                                         for step in scenario.steps]})
    if any(step.check == "launch" for step in scenario.steps) and (not allow_launch or not serial):
        raise ValueError("Scenario launch steps require both --allow-launch and --serial.")
    if any(step.check == "process" for step in scenario.steps) and not serial:
        raise ValueError("Scenario process checks require --serial.")
    device_check, serial = select_device(serial, runner)
    checks = [device_check]
    for step in scenario.steps:
        if checks[-1].status != "pass":
            checks.append(Check(step.check, "skip", "An earlier prerequisite did not pass.",
                                "Resolve the first non-passing check and rerun."))
        elif step.check == "installation":
            checks.append(check_installation(scenario.package, serial, runner))
        elif step.check == "process":
            checks.append(check_process(scenario.package, serial, runner, samples=step.samples, sleeper=sleeper))
        else:
            checks.append(launch_activity(scenario.package, step.activity, serial, runner))
    return checks


def build_report(package, checks):
    counts = {status: sum(check.status == status for check in checks)
              for status in ("pass", "fail", "error", "skip")}
    return {"schema_version": 1, "package": package,
            "passed": all(check.status == "pass" for check in checks),
            "summary": counts,
            "checks": [{"step": index, **asdict(check)} for index, check in enumerate(checks, 1)]}


def markdown_report(report):
    counts = report["summary"]
    lines = ["# Android QA smoke report", "",
             f"Package: `{report['package']}`", "",
             f"Result: **{'PASS' if report['passed'] else 'NOT PASSED'}**", "",
             f"Passed: {counts['pass']} | Failed: {counts['fail']} | Errors: {counts['error']} | Skipped: {counts['skip']}",
             ""]
    for check in report["checks"]:
        lines.extend([f"## {check['step']}. {check['name']} — {check['status'].upper()}",
                      "", check["detail"], ""])
        if check["next_step"]:
            lines.extend([f"Next step: {check['next_step']}", ""])
    lines.append("Activity-start and process-sampling results do not prove UI health or crash-free execution.")
    return "\n".join(lines) + "\n"


def main(argv=None, *, runner=adb, out=None, err=None):
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("package", nargs="?", help="Android application ID, e.g. com.example.app")
    parser.add_argument("--serial", help="Explicit ADB device selector; not included in reports")
    parser.add_argument("--launch", metavar="ACTIVITY",
                        help="Opt in to starting a named activity; requires --serial")
    parser.add_argument("--process-samples", type=int, metavar="N", help="Sample exact-name process (1–5); requires --serial")
    parser.add_argument("--scenario", type=Path, help="Read a version-1 JSON smoke scenario")
    parser.add_argument("--allow-launch", action="store_true", help="Authorize scenario launch steps")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--output", type=Path, help="Save report to a new file (no overwrite)")
    args = parser.parse_args(argv)
    if args.output and (args.output.exists() or args.output.is_symlink()):
        print("Unable to save report; choose an unused writable path.", file=err)
        return 2
    if args.scenario is not None:
        if args.package is not None or args.launch is not None or args.process_samples is not None:
            parser.error("--scenario cannot be combined with package, --launch or --process-samples")
        try:
            scenario = load_scenario(args.scenario)
            if any(step.check == "launch" for step in scenario.steps) and (not args.allow_launch or not args.serial):
                raise ValueError("Scenario launch steps require both --allow-launch and --serial.")
            if any(step.check == "process" for step in scenario.steps) and not args.serial:
                raise ValueError("Scenario process checks require --serial.")
        except ValueError as exc:
            parser.error(str(exc))
        package = scenario.package
        checks = run_scenario(scenario, args.serial, runner, allow_launch=args.allow_launch)
    else:
        if args.allow_launch:
            parser.error("--allow-launch is only for --scenario")
        if args.package is None or not PACKAGE.fullmatch(args.package):
            parser.error("provide a valid application ID or --scenario")
        if args.launch is not None and (not args.serial or not ACTIVITY.fullmatch(args.launch)):
            parser.error("--launch requires --serial and an activity class such as .MainActivity")
        if args.process_samples is not None and (not args.serial or not 1 <= args.process_samples <= 5):
            parser.error("--process-samples requires --serial and an integer from 1 to 5")
        package = args.package
        checks = smoke(package, args.serial, runner, activity=args.launch, process_samples=args.process_samples)
    report = build_report(package, checks)
    payload = (markdown_report(report) if args.format == "markdown"
               else json.dumps(report, indent=2) + "\n")
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(payload)
        except OSError:
            print("Unable to save report; choose an unused writable path.", file=err)
            return 2
    out.write(payload)
    return 0 if report["passed"] else 1
