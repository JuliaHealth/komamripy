"""Unit tests for scripts/update_deps.py."""

import importlib.util
import json
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "update_deps.py"
_SPEC = importlib.util.spec_from_file_location("update_deps", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
update_deps = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(update_deps)


def _sample_juliapkg():
    return {
        "julia": "~1.11",
        "packages": {
            "KomaMRI": {"uuid": "6a340f8b", "version": "=0.15.0"},
            "KomaMRIBase": {"uuid": "d0bc0b20", "version": "=0.15.2"},
        },
    }


def test_compute_version_updates_no_changes():
    current = _sample_juliapkg()
    resolved = {"KomaMRI": "0.15.0", "KomaMRIBase": "0.15.2"}

    updated, changes = update_deps.compute_version_updates(current, resolved)

    assert changes == []
    assert updated == current


def test_compute_version_updates_does_not_mutate_input():
    current = _sample_juliapkg()
    resolved = {"KomaMRI": "0.15.1", "KomaMRIBase": "0.15.2"}

    updated, changes = update_deps.compute_version_updates(current, resolved)

    assert changes == ["KomaMRI: 0.15.0 → 0.15.1"]
    assert updated["packages"]["KomaMRI"]["version"] == "=0.15.1"
    assert current["packages"]["KomaMRI"]["version"] == "=0.15.0"


def test_bump_pyproject_version_only_updates_project_version(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "komamripy"\nversion = "0.0.15"\nother_version = "1.2.3"\n',
        encoding="utf-8",
    )

    new_version = update_deps.bump_pyproject_version(pyproject)

    assert new_version == "0.0.16"
    content = pyproject.read_text(encoding="utf-8")
    assert 'version = "0.0.16"' in content
    assert 'other_version = "1.2.3"' in content


def test_bump_pyproject_version_missing_returns_none(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "komamripy"\n', encoding="utf-8")

    assert update_deps.bump_pyproject_version(pyproject) is None


def test_format_pr_body():
    body = update_deps.format_pr_body(
        ["KomaMRI: 0.15.0 → 0.15.1", "KomaMRIBase: 0.15.2 → 0.15.3"]
    )
    assert body == (
        "## Version Changes\n\n"
        "- **KomaMRI**: 0.15.0 → 0.15.1\n"
        "- **KomaMRIBase**: 0.15.2 → 0.15.3"
    )


def test_resolve_julia_versions_parses_output(monkeypatch):
    mock_run = MagicMock(
        return_value=subprocess.CompletedProcess(
            args=["julia"],
            returncode=0,
            stdout="KomaMRI\t0.15.1\nKomaMRIBase\t0.15.2\n",
            stderr="",
        )
    )
    monkeypatch.setattr(update_deps.subprocess, "run", mock_run)

    resolved = update_deps.resolve_julia_versions(["KomaMRI", "KomaMRIBase"])

    assert resolved == {"KomaMRI": "0.15.1", "KomaMRIBase": "0.15.2"}
    julia_cmd = mock_run.call_args.args[0]
    assert '["KomaMRI", "KomaMRIBase"]' in julia_cmd[2]


@pytest.mark.parametrize(
    "exc",
    [
        FileNotFoundError("julia not found"),
        subprocess.TimeoutExpired(cmd="julia", timeout=600),
    ],
)
def test_resolve_julia_versions_exits_on_subprocess_error(monkeypatch, exc):
    monkeypatch.setattr(update_deps.subprocess, "run", MagicMock(side_effect=exc))

    with pytest.raises(SystemExit) as exit_info:
        update_deps.resolve_julia_versions(["KomaMRI"])

    assert exit_info.value.code == 1


def test_main_dry_run_leaves_files_untouched(tmp_path, monkeypatch, capsys):
    juliapkg_dir = tmp_path / "src" / "komamripy"
    juliapkg_dir.mkdir(parents=True)
    juliapkg_path = juliapkg_dir / "juliapkg.json"
    original_juliapkg = json.dumps(_sample_juliapkg(), indent=2) + "\n"
    juliapkg_path.write_text(original_juliapkg, encoding="utf-8")

    pyproject_path = tmp_path / "pyproject.toml"
    original_pyproject = '[project]\nname = "komamripy"\nversion = "0.0.15"\n'
    pyproject_path.write_text(original_pyproject, encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        update_deps,
        "resolve_julia_versions",
        lambda _pkgs: {"KomaMRI": "0.15.1", "KomaMRIBase": "0.15.2"},
    )

    assert update_deps.main(["--dry-run"]) == 0
    assert juliapkg_path.read_text(encoding="utf-8") == original_juliapkg
    assert pyproject_path.read_text(encoding="utf-8") == original_pyproject
    assert "- **KomaMRI**: 0.15.0 → 0.15.1" in capsys.readouterr().out


def test_main_updates_files_when_changed(tmp_path, monkeypatch, capsys):
    juliapkg_dir = tmp_path / "src" / "komamripy"
    juliapkg_dir.mkdir(parents=True)
    juliapkg_path = juliapkg_dir / "juliapkg.json"
    juliapkg_path.write_text(
        json.dumps(_sample_juliapkg(), indent=2) + "\n", encoding="utf-8"
    )

    pyproject_path = tmp_path / "pyproject.toml"
    pyproject_path.write_text(
        '[project]\nname = "komamripy"\nversion = "0.0.15"\n', encoding="utf-8"
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        update_deps,
        "resolve_julia_versions",
        lambda _pkgs: {"KomaMRI": "0.15.1", "KomaMRIBase": "0.15.2"},
    )

    assert update_deps.main([]) == 0
    updated_pkg = json.loads(juliapkg_path.read_text(encoding="utf-8"))
    assert updated_pkg["packages"]["KomaMRI"]["version"] == "=0.15.1"
    assert 'version = "0.0.16"' in pyproject_path.read_text(encoding="utf-8")
    assert "- **KomaMRI**: 0.15.0 → 0.15.1" in capsys.readouterr().out
