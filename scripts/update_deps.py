"""Resolve KomaMRI dependencies and update juliapkg.json and pyproject.toml."""

import argparse
import copy
import json
import re
import subprocess
import sys
from pathlib import Path

_VERSION_LINE_RE = re.compile(r'^(version\s*=\s*")(\d+)\.(\d+)\.(\d+)(")', re.MULTILINE)


def resolve_julia_versions(pkg_names: list[str]) -> dict[str, str]:
    """Resolve package versions from the Julia General registry.

    Args:
        pkg_names: Julia package names to resolve.

    Returns:
        Dict mapping package names to resolved version strings.
    """
    names_literal = json.dumps(pkg_names)
    julia_code = f"""
import Pkg
names = {names_literal}
Pkg.Registry.update()
Pkg.activate(; temp=true)
Pkg.add(names)

resolved = Dict(pkg.name => pkg.version for pkg in values(Pkg.dependencies()))
for name in names
    println(name, '\\t', resolved[name])
end
"""

    try:
        result = subprocess.run(
            ["julia", "-e", julia_code],
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError:
        print("Error: Julia not found. Install Julia.", file=sys.stderr)
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("Error: Julia resolution timed out (10 min).", file=sys.stderr)
        sys.exit(1)

    if result.returncode != 0:
        print(f"Julia resolution failed:\n{result.stderr}", file=sys.stderr)
        sys.exit(1)

    return dict(
        line.split("\t", 1) for line in result.stdout.splitlines() if "\t" in line
    )


def compute_version_updates(
    current: dict, resolved: dict[str, str]
) -> tuple[dict, list[str]]:
    """Compute updated juliapkg metadata and human-readable change descriptions.

    Args:
        current: Parsed contents of ``juliapkg.json``.
        resolved: Mapping from package name to resolved version string.

    Returns:
        Tuple of ``(updated_juliapkg, changes)`` without mutating ``current``.
    """
    updated = copy.deepcopy(current)
    changes: list[str] = []

    for pkg, meta in updated["packages"].items():
        old_version = meta["version"].lstrip("=")
        new_version = resolved[pkg]
        if old_version != new_version:
            changes.append(f"{pkg}: {old_version} → {new_version}")
            meta["version"] = f"={new_version}"

    return updated, changes


def bump_pyproject_version(pyproject_path: Path) -> str | None:
    """Increment the patch component of the project version in ``pyproject.toml``.

    Returns:
        The new version string, or ``None`` if no version field was matched.
    """
    content = pyproject_path.read_text(encoding="utf-8")
    match = _VERSION_LINE_RE.search(content)
    if not match:
        return None

    prefix, major, minor, patch, suffix = match.groups()
    new_version = f"{major}.{minor}.{int(patch) + 1}"
    updated = _VERSION_LINE_RE.sub(rf"{prefix}{new_version}{suffix}", content, count=1)
    pyproject_path.write_text(updated, encoding="utf-8")
    return new_version


def format_pr_body(changes: list[str]) -> str:
    """Format dependency changes for the automated pull request."""
    lines = ["## Version Changes", ""]
    for change in changes:
        package, versions = change.split(": ", 1)
        lines.append(f"- **{package}**: {versions}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for resolving and applying KomaMRI dependency updates."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned version changes without modifying any files.",
    )
    args = parser.parse_args(argv)

    juliapkg_path = Path("src/komamripy/juliapkg.json")
    pyproject_path = Path("pyproject.toml")

    current = json.loads(juliapkg_path.read_text(encoding="utf-8"))
    pkg_names = list(current["packages"].keys())
    resolved = resolve_julia_versions(pkg_names)

    updated_juliapkg, changes = compute_version_updates(current, resolved)
    if not changes:
        return 0

    if not args.dry_run:
        juliapkg_path.write_text(
            json.dumps(updated_juliapkg, indent=2) + "\n", encoding="utf-8"
        )
        bump_pyproject_version(pyproject_path)

    print(format_pr_body(changes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
