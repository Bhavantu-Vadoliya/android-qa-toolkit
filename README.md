# Android QA Toolkit

A local-first Python command-line companion for repeatable Android smoke testing.
Designed for independent developers and small Android teams who want a focused
ADB sanity check rather than a complete UI automation framework.
It checks whether ADB sees a ready device, whether a chosen app package can
be found, and (only on explicit request) whether Android reports a successful
activity start. Optional exact-name process sampling checks for a common PID
across bounded observations. It generates actionable reports without retaining
raw ADB responses, process IDs or device serials.

## Quick demo (no Android device needed)

```sh
python scripts/demo.py
```

The demo uses synthetic responses only and never executes ADB.

## Run the preview

Requirements: Python 3.10+ and Android SDK Platform Tools (ADB) on PATH.
Use a test device you own or are authorized to test, and authorize USB debugging
on that device. No dependencies beyond the Python standard library.

From the project root:

```sh
python3 -m android_qa com.example.app
python3 -m android_qa com.example.app --serial YOUR_TEST_DEVICE --output report.json
python3 -m android_qa com.example.app --serial YOUR_TEST_DEVICE --launch .MainActivity
python3 -m android_qa com.example.app --serial YOUR_TEST_DEVICE --process-samples 3
python3 -m unittest discover -s tests -v
```

Replace the example package with the exact installed application ID. If you
have several devices, select the intended device with `--serial`. Without it,
the toolkit resolves ADB's default serial once and pins subsequent commands to
that serial. If the device disappears, it does not fall back to another serial.
This does not distinguish a device that reconnects with the same serial.
The optional launch changes the selected test device's foreground UI and may
trigger normal app startup behavior (including network requests). It requires
a device serial and an explicit activity class. It does not force-stop or clear
app data, and uses a 25-second host-side timeout. A timeout may leave a launch
in progress. Exit 0 indicates all checks passed; 1 indicates a failed or errored check;
2 indicates CLI input or report-write failure.

## Repeatable scenarios and reports

Use the sample scenario files as a starting point. Replace the example package
and activity classes with those from your authorized test build. For a read-only
routine, run:

```sh
python3 -m android_qa --scenario examples/read-only.json --format markdown
```

For a scenario containing activity launches, both an explicit device serial
and consent flag are required:

```sh
python3 -m android_qa --scenario examples/smoke.json --serial YOUR_TEST_DEVICE --allow-launch --format markdown --output report.md
```

A scenario contains exactly the schema version, package, and a list of up to
10 ordered steps. First comes installation, followed by zero or more named
activity launches and/or process checks. A process check has the form
`{"check": "process", "samples": 3}` and requires an explicit device serial.
Samples (1–5) are taken one second apart; individual queries are bounded by
a 10-second host timeout. The check looks for at least one common PID
at each sample, not continuous liveness. Custom-named processes, permission
restrictions and PID reuse can affect interpretation. Device readiness is checked automatically. If a check fails,
all remaining steps are reported as skipped. Malformed files, duplicate JSON
keys, unknown fields and arbitrary shell commands are rejected before ADB
execution. The JSON file must be UTF-8 and at most 32 KiB.

JSON reports include numbered checks and a summary of pass/fail/error/skip
counts. Markdown reports give the same evidence and actionable next steps in a
format convenient for issue drafts. Output files are never overwritten. Review
reports before sharing; the application ID is still included.

The reports in `examples/synthetic-report.json` and
`examples/synthetic-report.md` are generated from simulated responses, not a
physical-device session. See the [device validation checklist](docs/device-validation.md)
for the outstanding real-device test matrix.

## Portable CLI

Build a Python zip application (no pip packages required):

```sh
python scripts/build_zipapp.py
python dist/android-qa.pyz --version
python dist/android-qa.pyz --help
```

The file still requires Python 3.10+ and ADB for real-device commands; it is
not a native binary. The builder refuses to overwrite an existing file.
For a new build, choose a new path with `--output`.

## What the toolkit does not do

By default the tool performs only connectivity and installation checks. It
never captures screenshots, dumps UI, collects logcat, inspects user content,
or transmits reports. The application ID is included in JSON;
review it before sharing. It is not a full QA suite, and cannot establish
that an app works just because it is installed or an activity was started.
Launch success is Android's reported activity-start result, not proof of UI
health, crash-free execution, cold-start timing, or functional correctness.
Package visibility, aliases, Android versions and device profiles may affect
results. Unknown response formats are treated as unconfirmed, not success.

## Next steps

- Physical Android and emulator validation across OS versions
- Validate CI on GitHub-hosted Windows, macOS and Linux runners
- Gather genuine tester feedback and expand checks based on real workflows

## Status

Early public-preview candidate (0.1.0rc1), distributed under the [MIT license](LICENSE).
Automated synthetic tests have been run locally. Physical-device validation is
not yet complete; this is not a stable release. Feedback and reproducible
issues from authorized test devices are welcome.

## References

- [Android Developers: Android Debug Bridge](https://developer.android.com/tools/adb)
- [AOSP activity-manager implementation](https://android.googlesource.com/platform/frameworks/base/+/08e20afd61c8/services/core/java/com/android/server/am/ActivityManagerShellCommand.java)

- [AOSP Toybox pidof help](https://android.googlesource.com/platform/external/toybox/+/718f34d/generated/help.h)
