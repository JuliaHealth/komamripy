"""Fast unit tests for komamripy's Python interface (no Julia runtime required)."""

import sys
import types
from unittest.mock import MagicMock

import pytest

import komamripy as km
from komamripy import _backends, _session


def test_version_does_not_start_julia(monkeypatch):
    monkeypatch.setattr(_session, "_session", None)
    monkeypatch.setattr(
        km,
        "get_julia",
        MagicMock(side_effect=AssertionError("Julia should not start")),
    )
    assert isinstance(km.__version__, str)
    assert km.__version__


@pytest.mark.parametrize("name", ["__test_probe__", "__wrapped__", "__custom_dunder__"])
def test_dunder_probes_do_not_start_julia(monkeypatch, name):
    mock_get_julia = MagicMock(side_effect=AssertionError("Julia should not start"))
    monkeypatch.setattr(km, "get_julia", mock_get_julia)

    with pytest.raises(AttributeError):
        getattr(km, name)

    mock_get_julia.assert_not_called()


def test_dir_without_active_session(monkeypatch):
    monkeypatch.setattr(_session, "_session", None)
    monkeypatch.setattr(
        km,
        "get_julia",
        MagicMock(side_effect=AssertionError("Julia should not start")),
    )

    entries = dir(km)
    for expected in (
        "__version__",
        "get_julia",
        "load_cuda",
        "load_metal",
        "load_amdgpu",
        "load_oneapi",
        "base",
        "core",
        "files",
        "plots",
    ):
        assert expected in entries


def test_dir_with_active_session(monkeypatch):
    fake_jl = MagicMock()
    fake_jl.Base.names.return_value = ["Scanner", "simulate", "brain_phantom2D"]
    monkeypatch.setattr(_session, "_session", fake_jl)

    entries = dir(km)
    assert "Scanner" in entries
    assert "simulate" in entries
    assert "brain_phantom2D" in entries
    fake_jl.Base.names.assert_called_once_with(fake_jl.KomaMRI)


@pytest.mark.parametrize(
    ("alias", "julia_module"),
    [
        ("base", "KomaMRIBase"),
        ("core", "KomaMRICore"),
        ("files", "KomaMRIFiles"),
        ("plots", "KomaMRIPlots"),
    ],
)
def test_julia_module_aliases(monkeypatch, alias, julia_module):
    sentinel = object()
    fake_jl = types.SimpleNamespace(**{julia_module: sentinel})
    monkeypatch.setattr(km, "get_julia", lambda: fake_jl)

    assert getattr(km, alias) is sentinel


def test_attribute_forwarding_and_missing_attribute(monkeypatch):
    scanner = object()
    fake_jl = types.SimpleNamespace(Scanner=scanner)
    monkeypatch.setattr(km, "get_julia", lambda: fake_jl)

    assert km.Scanner is scanner

    with pytest.raises(AttributeError, match="KomaMRI does not expose it"):
        _ = km.nonexistent_symbol


def test_get_julia_initializes_once_and_caches(monkeypatch):
    monkeypatch.setattr(_session, "_session", None)
    fake_main = MagicMock()
    fake_juliacall = types.SimpleNamespace(Main=fake_main)
    monkeypatch.setitem(sys.modules, "juliacall", fake_juliacall)

    first = _session.get_julia()
    second = _session.get_julia()

    assert first is fake_main
    assert second is fake_main
    fake_main.seval.assert_called_once_with("using KomaMRI")


@pytest.mark.parametrize(
    ("loader", "package"),
    [
        (_backends.load_cuda, "CUDA"),
        (_backends.load_metal, "Metal"),
        (_backends.load_amdgpu, "AMDGPU"),
        (_backends.load_oneapi, "oneAPI"),
    ],
)
def test_backend_loaders_when_installed(monkeypatch, loader, package):
    fake_jl = MagicMock()
    fake_jl.Base.find_package.return_value = f"/path/to/{package}"
    monkeypatch.setattr(_backends, "get_julia", lambda: fake_jl)

    loader()

    fake_jl.Base.find_package.assert_called_once_with(package)
    fake_jl.seval.assert_called_once_with(f"using {package}")


@pytest.mark.parametrize(
    ("loader", "package"),
    [
        (_backends.load_cuda, "CUDA"),
        (_backends.load_metal, "Metal"),
        (_backends.load_amdgpu, "AMDGPU"),
        (_backends.load_oneapi, "oneAPI"),
    ],
)
def test_backend_loaders_when_missing(monkeypatch, loader, package):
    fake_jl = MagicMock()
    fake_jl.Base.find_package.return_value = None
    monkeypatch.setattr(_backends, "get_julia", lambda: fake_jl)

    loader()

    fake_jl.Base.find_package.assert_called_once_with(package)
    assert [call.args[0] for call in fake_jl.seval.call_args_list] == [
        f'import Pkg; Pkg.add("{package}")',
        f"using {package}",
    ]
