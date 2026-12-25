# Physical-device validation checklist

Status: NOT EXECUTED. Only synthetic ADB testing has run so far.

Use your own test device or an emulator you are authorized to use, a test app
without personal information, USB debugging authorized on the device, and an
explicit device selector. Launch tests will foreground the intended activity
and may trigger its ordinary startup behavior. Do not use production accounts.

## Record (without device serials or personal data)

- Android API level, test-app build version, OS/platform-tools version
- Test case, expected outcome, observed outcome, pass/fail, and date
- If results differ, document exact reproduction steps and sanitized evidence

## Test matrix

| Case | Expected |
| --- | --- |
| ADB unavailable | Error with remediation |
| Device disconnected or unauthorized | Device fails; scenario steps skipped |
| Multiple devices, no selector | Device selection fails; no launch |
| Exact supported application ID installed | Installation passes |
| Valid nonexistent test application ID | Installation not confirmed |
| Explicit authorized test activity | Android activity start result classified |
| Nonexistent activity | Launch fails and later steps skipped |
| Unexported/permission-denied test activity | Permission failure or command error |
| Existing foreground target | Report existing activity if Android reports reuse |
| Exact-name process present | Process sample reports presence |
| Exact-name process absent | Process not observed; does not prove a crash |
| Multiple bounded samples | Common PID observed or process replacement reported |
| Process command unsupported | Error, not a fabricated absence |
| Malformed scenario / launch without consent flags | Exit 2 before ADB execution |
| Output path already exists | Existing report remains unchanged |
| Report privacy inspection | No serial, raw package paths, or raw diagnostics |

Use separate empty output files. Never intentionally trigger real system
failures, expose secrets, or modify application data to test error handling.
For a timeout or unknown result, inspect the test device manually; do not
assume the app stopped or that a crash occurred.

## Coverage limitation

A successful start does not prove UI correctness, absence of crashes, or
correct data handling. The launch check relies on Android's reported result
and can vary by Android version or device profile. Genuine physical-device
results should be recorded before a public stable release.
