# Installation

InnerPy needs **Python 3.8 or newer** and has **no dependencies**.

## With pip

Install straight from GitHub. Pick the branch that matches the stability you want:

```bash
pip install "git+https://github.com/InnerPy/InnerPy@stable"    # releases
pip install "git+https://github.com/InnerPy/InnerPy@nightly"   # upcoming, being validated
pip install "git+https://github.com/InnerPy/InnerPy@dev"       # active development
```

A tagged release can be pinned exactly:

```bash
pip install "git+https://github.com/InnerPy/InnerPy@v1.0.0"
```

Check the result:

```bash
python -c "import innerpy; print(innerpy.__version__)"
python -m innerpy --version
```

## Without pip: copy the package

InnerPy is a single pure-Python package, `src/innerpy`. Copy that folder anywhere
that is on `sys.path` and it works:

```text
your_project/
└── vendor/
    └── innerpy/        <- the folder src/innerpy from this repository
```

```python
import sys
sys.path.insert(0, "vendor")
import innerpy
```

This is how applications with their own packaging (for example a phone app that
downloads InnerPy at run time) use it. See [Embedding InnerPy](embedding.md).

## From a checkout (development)

```bash
git clone -b dev https://github.com/InnerPy/InnerPy
cd InnerPy
pip install -e .
python -m unittest discover -s tests -t tests
```

## Supported Python versions

3.8, 3.9, 3.10, 3.11, 3.12 and 3.13. CI runs the test suite on all of them.
