# Contributing

The project is an early MIT-licensed preview. Contributions and reproducible
feedback are welcome. Start with a focused issue or pull request.

## Development

Python 3.10+ is required. No third-party runtime dependencies are used.
From a source checkout:

```sh
python -m unittest discover -s tests -v
python scripts/demo.py
python scripts/build_zipapp.py
```

Add synthetic fixtures for new failure modes. For Android integration tests,
use an owned or authorized emulator/test device. Document Android API levels,
observed outputs, and known limitations without revealing device identifiers,
credentials, client code or personal data. Never classify a synthetic result
as a physical-device result. Keep changes focused and describe side effects.

Prefer bounded queries, argument validation, local-only reports, opt-in
actions, and conservative handling of unexpected platform responses. Do not
add arbitrary shell-command execution or collect raw logs by default.
