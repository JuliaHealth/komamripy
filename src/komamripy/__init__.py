"""komamripy — a Python interface to KomaMRI.jl, the Julia MRI simulator.

komamripy mirrors the KomaMRI Julia namespace through juliacall: any name that
KomaMRI exposes is available as an attribute of ``komamripy``. As a result,
Julia code translates to Python almost line for line.

Julia::

    using KomaMRI
    using CUDA  # Load GPU backend

    sys = Scanner()
    obj = brain_phantom2D()
    seq = PulseDesigner.EPI_example()
    sim_params = KomaMRICore.default_sim_params()
    raw = simulate(obj, seq, sys; sim_params)

Python::

    import komamripy as km
    import numpy as np

    km.load_cuda()  # Load GPU backend
    sys = km.Scanner()
    obj = km.brain_phantom2D()
    seq = km.PulseDesigner.EPI_example()
    sim_params = km.core.default_sim_params()
    raw = km.simulate(obj, seq, sys, sim_params=sim_params)

Simulation results are returned as Julia objects; use ``numpy.asarray`` to
convert array-like results (such as a ``"mat"`` signal) into NumPy arrays.

GPU backends can be loaded with:
- km.load_cuda()      # NVIDIA GPUs
- km.load_metal()     # Apple Silicon
- km.load_amdgpu()    # AMD GPUs
- km.load_oneapi()    # Intel GPUs (experimental)

Once a backend is loaded, gpu=true is used by default in simulations.
"""

from importlib.metadata import PackageNotFoundError, version

from . import _session
from ._backends import load_amdgpu, load_cuda, load_metal, load_oneapi
from ._session import get_julia

try:
    __version__ = version("komamripy")
except PackageNotFoundError:
    __version__ = "0.0.0.dev0"

__all__ = [
    "__version__",
    "get_julia",
    "load_cuda",
    "load_metal",
    "load_amdgpu",
    "load_oneapi",
]

_JULIA_MODULE_ALIASES = {
    "base": "KomaMRIBase",
    "core": "KomaMRICore",
    "files": "KomaMRIFiles",
    "plots": "KomaMRIPlots",
}


def __dir__() -> list[str]:
    """Return module attributes without triggering lazy Julia startup."""
    attrs = set(__all__) | set(_JULIA_MODULE_ALIASES)
    if _session._session is not None:
        jl = _session._session
        attrs.update(str(name) for name in jl.Base.names(jl.KomaMRI))
    return sorted(attrs)


def __getattr__(name):
    """Resolve attribute access against the Julia session (the KomaMRI mirror).

    Python invokes this only when normal module lookup fails, so anything
    defined or imported in this module takes precedence, and the Julia session
    starts lazily on the first real attribute access.

    Note: any Python-side helper submodule added in future must be imported
    explicitly in this file, otherwise the mirror would shadow it whenever its
    name also exists in Julia (Julia's Base exports ``diff``, for instance).
    """
    # Avoid starting Julia just to answer dunder probes from the import system.
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(name)

    jl = get_julia()

    target = _JULIA_MODULE_ALIASES.get(name, name)

    try:
        return getattr(jl, target)
    except AttributeError as exc:
        raise AttributeError(
            f"module 'komamripy' has no attribute '{name}'; KomaMRI does not expose it"
        ) from exc
