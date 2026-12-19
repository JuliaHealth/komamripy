---
title: 'komamripy: Pulseq-compatible, high-performance MRI simulations in Python'
tags:
  - Python
  - Julia
  - MRI
  - Pulseq
  - Bloch simulation
authors:
  - name: Anvika Singhal
    orcid: 0009-0009-6590-1890
    affiliation: "1, 2"
  - name: Charles McGrath
    orcid: 0000-0002-3110-4051
    affiliation: 1
  - name: Daniel B. Ennis
    orcid: 0000-0001-7435-1311
    affiliation: 1
  - name: Carlos Castillo-Passi
    orcid: 0000-0001-6227-0477
    corresponding: true
    affiliation: 1
affiliations:
  - name: Department of Radiology, Stanford University, United States
    index: 1
    ror: 00f54p054
  - name: Department of Electrical Engineering, California Institute of Technology, United States
    index: 2
    ror: 05dxps055
date: 29 November 2026
bibliography: paper.bib
---

# Summary

Magnetic resonance imaging (MRI) scanners acquire data by producing a precisely timed sequence of radio-frequency pulses, magnetic field gradients, and data-acquisition windows. Computer simulation of this process lets researchers test new pulse sequences and image reconstruction methods and generate synthetic data without requiring access to a physical scanner. KomaMRI.jl [@CastilloPassi:2023] is an open-source MRI simulator written in Julia [@Bezanson:2017] that numerically solves the Bloch equations on CPUs and GPUs and accepts pulse sequences in the vendor-neutral Pulseq format [@Layton:2017].

`komamripy` makes KomaMRI.jl available from Python. It exposes the KomaMRI namespace to Python through `juliacall` [@PythonCall], so that Julia examples translate to Python almost line for line, and it installs a pinned Julia runtime and KomaMRI automatically so users do not need to install or write Julia. A complete simulation of an echo-planar imaging (EPI) acquisition of a 2D brain phantom takes a few lines:

```python
import komamripy as km

km.load_cuda()  # optional GPU backend
sys = km.Scanner()  # scanner hardware limits
obj = km.brain_phantom2D()  # digital phantom
seq = km.PulseDesigner.EPI_example()  # pulse sequence
raw = km.simulate(obj, seq, sys, sim_params={"return_type": "mat"})
```

# Statement of need

Most scientific computing and machine learning in MRI research happens in Python, with libraries such as NumPy, PyTorch, and JAX, and with MRI-specific tools such as PyPulseq for sequence design [@Ravi:2019] and SigPy for reconstruction [@Ong:2019]. KomaMRI.jl, however, is written entirely in Julia, which before now required Python users to either learn Julia or move data between two independent environments manually.

`komamripy` removes this barrier. Its target audience is MRI researchers, pulse-sequence developers, and others who work primarily with Python and want GPU-accelerated, Pulseq-compatible Bloch simulation integrated into their existing workflows. Typical uses as demonstrated by the bundled examples are:

- simulating a sequence designed in PyPulseq, using the `.seq` file as the interchange format, and reconstructing the result with SigPy;
- defining custom phantoms directly from NumPy arrays and saving and loading them as `.phantom` files;
- adding rigid-body motion to a phantom to study motion artifacts.

Python is the working language of emerging AI agents for MRI research. Code-generating LLMs also default strongly to Python [@Twist:2026]. Agent frameworks such as Agent4MR [@Zaiss:2026] and MRFoundry [@Wang:2026] generate pulse sequences in Python with PyPulseq and check them against simulation and depend on a reliable simulator they can call directly. In one MRFoundry example, the researcher had the agent replace a simulator it had written itself with KomaMRI [@Wang:2026]. Since `komamripy` installs with `pip` and provisions Julia and KomaMRI automatically, an agent working in a Python environment can add GPU-accelerated Bloch simulation of the sequences it writes, and pass the results to Python tools such as SigPy, without setting up a separate Julia toolchain.

# State of the field

General-purpose MRI simulators include JEMRIS [@Stocker:2010], a C++ simulator using CPU parallelism, and MRiLab [@Liu:2017], a GPU-accelerated simulator with multi-pool tissue models. KomaMRI.jl was compared against both in its original publication [@CastilloPassi:2023]. In Python, Sycomore [@Lamy:2020] also provides a C++-backed interface for Bloch and extended phase graph (EPG) simulations, though without Pulseq or multi-vendor GPU support.

The closest Python-native tool is MRzero [@Loktyushin:2021], a framework for automated, differentiable sequence design whose current simulation core (MRzero-Core) also simulates Pulseq sequences [@Endres:2024; @MRzeroCore]. The two have different trade-offs. MRzero's primary simulator uses phase distribution graphs (PDG), an extension of EPG that tracks phase distributions rather than individual spins. It is fast and differentiable in PyTorch, making it well suited to gradient-based sequence optimization, with accuracy governed by state-pruning thresholds and recent extensions addressing off-resonant and slice-selective RF pulses [@Endres:2024; @Dietz:2026; @MRzeroCore]. KomaMRI instead solves the Bloch equations per spin isochromat, which directly captures sequence timing, RF pulse shape, slice profiles, and motion during the acquisition at the cost of needing many spins for realistic images, a limitation that is becoming less constraining given the memory capacity of modern GPUs and TPUs [@CastilloPassi:2023; @KomaMRIRepo]. The two also differ in backend support and packaging: MRzero-Core builds on PyTorch and compiled Rust extensions distributed as Python wheels (with optional ISMRMRD export), whereas KomaMRI runs across NVIDIA, AMD, Apple, and experimental Intel GPUs and exports raw data in ISMRMRD format [@MRzeroCore; @KomaMRIRepo], with `komamripy` provisioning an automatic Julia runtime that adds a one-time download and compilation step.

Beyond multi-vendor GPU support and Pulseq/ISMRMRD interoperability, being written purely in Julia gives KomaMRI.jl two structural advantages. First, researchers can extend the simulator with custom spin-physics models, higher-order integrators, and composable rigid, non-rigid, or periodic flow motion without writing C++, CUDA, or Rust kernels. Second, the simulator is not tied to a specific automatic differentiation framework, allowing low-level GPU kernel programming for maximum simulation performance while still composing with compiler-level differentiation (Enzyme) and XLA/StableHLO compilation (Reactant) to target GPUs and TPUs and interoperate with JAX workflows.

`komamripy` wraps KomaMRI.jl rather than reimplementing the simulator in Python, as a reimplementation would duplicate an actively maintained codebase and struggle to stay in sync with it. Wrapping keeps a single source of truth for the physics so new KomaMRI features become available to Python users naturally. Improvements needed to optimize the Python experience, notably first-call latency, were contributed upstream to KomaMRI.jl where they also benefit Julia users (see *Software design*). This follows the approach of other Python front ends to Julia packages, such as PySR [@Cranmer:2023], whose Julia version-pinning strategy `komamripy` also adopts.

# Software design

**Namespace mirroring instead of hand-written bindings.** `komamripy` defines a module-level `__getattr__` that forwards any attribute not found in Python to the Julia `Main` module in which KomaMRI has been loaded. Short aliases (`km.base`, `km.core`, `km.files`, `km.plots`) map to the KomaMRI subpackages. The advantage is that the entire KomaMRI API is available without per-function wrapper code to write or maintain, and KomaMRI's Julia documentation applies directly to Python. The trade-offs are that Python users see Julia objects (array-like results are converted with `numpy.asarray`), that some field names keep KomaMRI's Unicode identifiers (e.g., `obj.Δw`, `ρ=`), and that Python-side docstrings and type hints are not available for mirrored names.

**Lazy Julia session.** Importing `komamripy` does not start Julia. The Julia runtime and KomaMRI are loaded on the first real attribute access and then cached, so tools that only import the package (e.g., test collection or documentation builds) avoid Julia start-up cost.

**Reproducible, automatically tracked dependencies.** A bundled `juliapkg.json` pins Julia to the 1.11 release series and pins exact versions of the KomaMRI packages; `juliacall` reads this file and provisions everything on first use. Pinning Julia resolved CI failures on some platforms when `juliacall` picked up a pre-installed Julia. Exact pins mean that each `komamripy` release corresponds to one tested set of KomaMRI versions. To keep pace with upstream releases, a weekly workflow uses Julia's package resolver to check for newer compatible KomaMRI versions; if any are found, it opens a pull request that merges automatically when continuous integration (CI) passes, which in turn tags a release and publishes it to PyPI.

**On-demand GPU backends.** Rather than pinning every vendor GPU package in `juliapkg.json`, helper functions (`load_cuda`, `load_metal`, `load_amdgpu`, `load_oneapi`) install the requested Julia backend on first use via `Pkg.add` and load it into the active session, keeping CPU-only installations lightweight.

**Reducing first-use latency upstream.** A fresh Julia session compiles each function on its first call, which for KomaMRI can take tens of seconds and is especially noticeable from Python, where every new process starts a new Julia session. As part of this work we added PrecompileTools.jl [@PrecompileTools] workloads to KomaMRI.jl's `KomaMRIBase`, `KomaMRICore`, and `KomaMRIFiles` subpackages, covering scanner, phantom, and sequence construction, simulation, and Pulseq and phantom file input/output, and subsequently added workloads for CUDA, AMDGPU, and Metal GPU extensions (guarded on Julia $\ge$ 1.11 where persistent GPU compiler caching is supported).

*[TODO: insert measured benchmark numbers, hardware, OS, versions compared (CPU: komamripy v0.0.6 vs v0.0.7; GPU: v0.0.9 vs v0.0.10), method (10 functions run 10 times in fresh Python subprocesses).]*

\autoref{fig:precompile} shows the effect on cold-start times when calling KomaMRI from Python.

![Cold-start time of common KomaMRI functions called from Python before and after adding precompilation workloads, on CPU (left) and GPU (right). Each function was run 10 times, each in a fresh Python subprocess. [TODO: hardware (CPU and GPU models), OS, Julia version, package versions compared, and what the bars and error bars show.]\label{fig:precompile}](precompile_benchmark.png)

**Testing and packaging.** The package is built with `uv` and published to PyPI through Trusted Publishing. Every built wheel and source distribution is smoke-tested before release, and an integration test runs each example script end to end. CI runs on Ubuntu, macOS, and Windows with Python 3.11 and 3.14, plus a linting job using `ruff`.

# Research impact statement

Verifiable signals of community readiness at the time of writing are: the package is developed openly under the JuliaHealth organization and distributed on PyPI with regular tagged releases since development began in June 2026; it is tested on three operating systems; its releases track KomaMRI automatically; and the work has fed back into KomaMRI.jl itself. The precompilation workloads developed for it are merged upstream and benefit all KomaMRI users, and KomaMRI.jl now includes fixes made specifically for `komamripy`, such as correct precision conversion of foreign arrays passed from Python (`PyArray`). `komamripy` also closed the long-standing KomaMRI.jl Python API feature request (issue #68).

`komamripy` is already used by other projects. MRFoundry [@Wang:2026; @MRFoundryRepo], an open-source skill package for AI-assisted MRI research, uses `komamripy` in its pulse-sequence skills to run KomaMRI Bloch simulations of agent-written PyPulseq sequences. MRISeqBench [@Fareed:2026], a benchmark of AI agents' ability to write MRI pulse sequences developed by several of the present authors, offers `komamripy` as one of three simulators that agents can call while designing sequences, alongside MRzero and KomaMRI in Julia. As of 18 December 2026, `komamripy` had been downloaded about 9,900 times from PyPI, including about 1,600 times in the preceding 30 days, according to pepy.tech. Note that these counts include automated downloads such as CI runs and mirrors.

# AI usage disclosure

AI tools were used for editorial support and revision during the preparation of this manuscript. Anthropic's Claude (Opus 5.5) and OpenAI's ChatGPT (Sol 6.1 xhigh) were used for limited design, code, and bug fixes. The authors reviewed, revised, and validated all AI-assisted content in the manuscript and software, checked every reference against its original source, and made all design and architectural decisions.

# Acknowledgements

This work was supported by Google Summer of Code 2026 through The Julia Language and the JuliaHealth organization. We also acknowledge computational and AI resource support from Google's TPU Research Cloud (TRC) program and the Gemini Academic Program.

# References
