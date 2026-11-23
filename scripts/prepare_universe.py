"""Export the explicit Universe allowlist. No network or Git operations."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def export_package(destination: Path, *, bootstrap: bool = False) -> list[str]:
    allowed = (ROOT / "universe-files.txt").read_text(encoding="utf-8").splitlines()
    if len(allowed) != len(set(allowed)):
        raise ValueError("Duplicate package allowlist entry")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Export destination must be empty; no existing files are overwritten")
    destination.mkdir(parents=True, exist_ok=True)
    copied = []
    for relative in allowed:
        original = ROOT / relative
        source = original.resolve()
        if not source.is_relative_to(ROOT) or original.is_symlink():
            raise ValueError("Package source escapes the project")
        if bootstrap and relative == "thumbnail.png":
            continue
        if not source.is_file():
            raise ValueError(f"Required candidate file missing: {relative}")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied.append(relative)
    return copied


if __name__ == "__main__":
    manifest = tomllib.loads((ROOT / "typst.toml").read_text(encoding="utf-8"))
    package = manifest["package"]
    default = ROOT / "build/submission/packages/preview" / package["name"] / package["version"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=default)
    arguments = parser.parse_args()
    copied = export_package(arguments.output.resolve())
    print(f"Exported {len(copied)} allowlisted package files.")
