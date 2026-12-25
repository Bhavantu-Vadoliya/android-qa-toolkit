# Security and privacy

The toolkit works locally and is designed for authorized Android QA. It does
not include telemetry or a backend. ADB must be explicitly authorized on the
test device. The toolkit does not bypass Android permissions. It does not
request root, force-stop apps, clear data, or collect logcat and UI contents.

Starting activities can change the device's foreground UI and trigger normal
app behavior. Use a test account, test app and an explicitly selected device.

Reports include the chosen application ID, fixed messages and check
outcomes. Review them before sharing. Do not post raw credentials, device
serials, user data or proprietary logs in public issues.

For a security issue, avoid filing publicly with exploit or secret details.
If private vulnerability reporting is enabled on the eventual GitHub
repository, use that channel. Until a maintainer contact is published, report
only non-sensitive symptoms publicly or ask for a private contact method.
