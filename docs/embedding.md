# Embedding InnerPy in an application

InnerPy is designed to be used by other projects, including as a **separately
installed, updatable component**: the application does not ship InnerPy inside its
own package but downloads it, and lets the user update it. This page describes the
contract that makes that safe. It is written for any application. It is not tied to
a particular one.

## The contract

* InnerPy is one pure-Python package: the folder `src/innerpy/`.
* It has **no dependencies** and no compiled code, so the same files run on every
  architecture.
* It supports Python 3.8 to 3.13.
* Its version lives in one file, `src/innerpy/_version.py`, in one line:
  `__version__ = "X.Y.Z"`. It can be read **without importing** the package.
* The public API follows [Semantic Versioning](https://semver.org/). Within one
  major version, an application can update freely.
* Nothing is global: two copies of different versions never share state, and
  importing InnerPy never starts threads or opens connections.

## Getting it

Every branch is downloadable as a ZIP from GitHub:

```text
https://github.com/InnerPy/InnerPy/archive/refs/heads/stable.zip
https://github.com/InnerPy/InnerPy/archive/refs/heads/nightly.zip
https://github.com/InnerPy/InnerPy/archive/refs/heads/dev.zip
https://github.com/InnerPy/InnerPy/archive/refs/tags/v1.0.0.zip      # a release
```

The archive contains a single top-level folder (`InnerPy-<branch>/`). The part to
keep is `InnerPy-<branch>/src/innerpy/`.

| Branch | Meaning for an updater |
| ------ | ---------------------- |
| `stable` | Releases. The sensible default for end users. |
| `nightly` | Upcoming changes under test. Offer it as an opt-in. |
| `dev` | Active development, may be broken. Offer it to developers only. |

## Installing and updating

A reliable procedure, in any language:

1. Download the ZIP of the chosen branch to a temporary file.
2. Extract it into a **new, empty temporary directory**.
3. Check that `<tmp>/InnerPy-<branch>/src/innerpy/__init__.py` exists.
4. Replace the installed copy: move the old `innerpy/` folder aside, move the new
   one in, delete the old one. If anything fails, move the old one back.
5. Make the install directory part of `sys.path`, **before** importing:
   `sys.path.insert(0, install_dir)`.

Python reference implementation (standard library only):

```python
import io, os, re, shutil, sys, tempfile, urllib.request, zipfile

REPO = "InnerPy/InnerPy"

def read_version(path):
    """Read __version__ from a _version.py without importing the package."""
    with open(path, encoding="utf-8") as handle:
        match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', handle.read())
    return match.group(1) if match else ""

def remote_version(branch):
    url = "https://raw.githubusercontent.com/%s/%s/src/innerpy/_version.py" % (REPO, branch)
    with urllib.request.urlopen(url, timeout=20) as response:
        match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', response.read().decode())
    return match.group(1) if match else ""

def install(branch, directory):
    url = "https://github.com/%s/archive/refs/heads/%s.zip" % (REPO, branch)
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    staging = tempfile.mkdtemp()
    try:
        archive.extractall(staging)                      # trusted: the project's own repo
        source = os.path.join(staging, os.listdir(staging)[0], "src", "innerpy")
        if not os.path.isfile(os.path.join(source, "__init__.py")):
            raise RuntimeError("the archive does not contain innerpy")
        os.makedirs(directory, exist_ok=True)
        target = os.path.join(directory, "innerpy")
        backup = target + ".old"
        if os.path.isdir(target):
            shutil.rmtree(backup, ignore_errors=True)
            os.replace(target, backup)
        try:
            shutil.copytree(source, target)
        except Exception:
            shutil.rmtree(target, ignore_errors=True)
            if os.path.isdir(backup):
                os.replace(backup, target)
            raise
        shutil.rmtree(backup, ignore_errors=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
```

Use `os.path.join(directory, "innerpy", "_version.py")` with `read_version()` to show
the installed version in a settings screen, and compare it with `remote_version()` to
tell the user an update exists. Neither needs to import InnerPy.

### Updating a running process

Python caches imported modules. To use a freshly installed version **restart the
process** (the dependable way). If you must reload in-process, drop every
`innerpy*` entry from `sys.modules` and import again, and make sure no object of the
old version is still used.

## Checking compatibility

Parse the major version and refuse to run a different major than the one you were
written for:

```python
import innerpy
if int(innerpy.__version__.split(".")[0]) != 1:
    raise RuntimeError("this application needs InnerPy 1.x")
```

Pre-release suffixes (`1.1.0.dev1`) appear on `nightly` and `dev`; compare only the
leading `X.Y.Z` if you need ordering.

## Wiring it to your HTTP stack

If the application already has HTTP settings (proxy, certificates, user agent,
caching, offline mode), implement the one-method
[`Transport`](guide-configuration.md#custom-transport) and pass it in. InnerPy
will use it for every request.

## Threads and processes

* `InnerPy` is thread-safe: share one instance.
* Requests block. In a GUI application, call InnerPy from a worker thread or use
  [`AsyncInnerPy`](guide-async.md), never from the UI thread.
* Cancelling an in-flight request is not possible (it is a blocking socket call).
  The usual pattern is to ignore the result of an obsolete request, and to check a
  cancellation flag between requests when issuing several.
* Results are immutable and can be passed between threads freely.

## Falling back to other tools

InnerPy cannot decipher signatures or run YouTube's JavaScript (see [Scope](scope.md)).
When `streams()` raises `NoStreamError`, applications typically hand the video to a
tool that can, such as yt-dlp. `NoStreamError.attempts` gives the reason per client for
your logs.

## License

InnerPy is GPL-3.0-or-later. An application that distributes InnerPy, or that is
a combined work with it, must be GPL-compatible. Downloading InnerPy at run time does
not by itself change what the application must do; if in doubt, ask a lawyer.
