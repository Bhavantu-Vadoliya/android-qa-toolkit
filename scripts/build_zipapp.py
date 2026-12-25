"""Build a deterministic Python zip application from the local package."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def build(target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    sources = sorted((ROOT / "android_qa").glob("*.py"))
    if not sources:
        raise RuntimeError("Missing application sources.")
    with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
        entries = [("__main__.py", b"from android_qa.cli import main\nraise SystemExit(main())\n")]
        entries += [(path.relative_to(ROOT).as_posix(), path.read_bytes()) for path in sources]
        for name, data in entries:
            info = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "android-qa.pyz")
    args = parser.parse_args()
    build(args.output)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
