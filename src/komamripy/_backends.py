"""GPU backend selection for komamripy.

Maps Python functions to Julia backend loading:
- load_cuda() → using CUDA
- load_metal() → using Metal
- load_amdgpu() → using AMDGPU
- load_oneapi() → using oneAPI

Once a backend is loaded, KomaMRI.jl automatically uses it with gpu=true by default.
"""

from ._session import get_julia


def _load_backend(package: str) -> None:
    """Install (if needed) and load a Julia GPU backend package."""
    jl = get_julia()
    if jl.Base.find_package(package) is None:
        jl.seval(f'import Pkg; Pkg.add("{package}")')
    jl.seval(f"using {package}")


def load_cuda() -> None:
    """Load CUDA backend: using CUDA"""
    _load_backend("CUDA")


def load_metal() -> None:
    """Load Metal backend: using Metal"""
    _load_backend("Metal")


def load_amdgpu() -> None:
    """Load AMDGPU backend: using AMDGPU"""
    _load_backend("AMDGPU")


def load_oneapi() -> None:
    """Load oneAPI backend: using oneAPI (experimental)"""
    _load_backend("oneAPI")
