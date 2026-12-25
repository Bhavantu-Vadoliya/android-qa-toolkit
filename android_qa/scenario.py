"""Strict, bounded declarative smoke scenario parsing (no command execution)."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+\Z")
ACTIVITY = re.compile(r"(?:\.[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*|[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)\Z")
MAX_BYTES = 32 * 1024
MAX_STEPS = 10


@dataclass(frozen=True)
class Step:
    check: str
    activity: str | None = None
    samples: int | None = None


@dataclass(frozen=True)
class Scenario:
    package: str
    steps: tuple[Step, ...]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Scenario JSON contains a duplicate key.")
        result[key] = value
    return result


def parse_scenario(data):
    if type(data) is not dict or set(data) != {"schema_version", "package", "steps"}:
        raise ValueError("Scenario requires exactly schema_version, package and steps.")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported scenario schema version; expected 1.")
    package = data["package"]
    if not isinstance(package, str) or len(package) > 255 or not PACKAGE.fullmatch(package):
        raise ValueError("Scenario requires a valid application ID.")
    raw = data["steps"]
    if type(raw) is not list or not 1 <= len(raw) <= MAX_STEPS:
        raise ValueError("Scenario must contain between 1 and 10 steps.")
    parsed = []
    for index, item in enumerate(raw):
        if type(item) is not dict:
            raise ValueError(f"Step {index + 1} must be an object.")
        if index == 0:
            if item != {"check": "installation"}:
                raise ValueError("The first step must be installation.")
            parsed.append(Step("installation"))
            continue
        if set(item) == {"check", "samples"} and item["check"] == "process":
            samples = item["samples"]
            if type(samples) is not int or not 1 <= samples <= 5:
                raise ValueError(f"Step {index + 1} process samples must be an integer from 1 to 5.")
            parsed.append(Step("process", samples=samples))
            continue
        if set(item) != {"check", "activity"} or item["check"] != "launch":
            raise ValueError(f"Step {index + 1} must be a launch or process check.")
        activity = item["activity"]
        if not isinstance(activity, str) or len(activity) > 255 or not ACTIVITY.fullmatch(activity):
            raise ValueError(f"Step {index + 1} has an invalid activity class.")
        parsed.append(Step("launch", activity))
    return Scenario(package, tuple(parsed))


def load_scenario(path: Path):
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ValueError("Scenario file could not be read.") from exc
    if len(raw) > MAX_BYTES:
        raise ValueError("Scenario exceeds 32 KiB.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Scenario is not valid UTF-8 JSON.") from exc
    return parse_scenario(data)
