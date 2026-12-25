> **Synthetic example only — not a real-device result.**

# Android QA smoke report

Package: `com.example.app`

Result: **NOT PASSED**

Passed: 2 | Failed: 1 | Errors: 0 | Skipped: 1

## 1. device — PASS

ADB reports a ready device.

## 2. installation — PASS

Package installation confirmed.

## 3. launch — FAIL

The requested activity could not be resolved.

Next step: Verify the package and activity class against the installed build manifest.

## 4. launch — SKIP

An earlier prerequisite did not pass.

Next step: Resolve the first non-passing check and rerun.

An activity-start result does not prove UI health or crash-free execution.
