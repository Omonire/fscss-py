"""Install and resolve the official FSCSS compiler distributed on npm.

Compilation is deliberately offline: this module only contacts npm when an
explicit install/update command is invoked.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

DEFAULT_ENGINE_VERSION = "1.2.7"
PACKAGE_NAME = "fscss"
_VERSION_RE = re.compile(r"^(?:latest|\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)$")


class EngineError(RuntimeError):
    """Raised when the npm compiler cannot be installed or resolved."""


def cache_root() -> Path:
    """Return the per-user directory used for the npm-installed compiler."""
    override = os.environ.get("FSCSS_ENGINE_HOME")
    if override:
        return Path(override).expanduser()
    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return base / "fscss" / "engine"
    if system == "Darwin":
        return Path.home() / "Library" / "Caches" / "fscss" / "engine"
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "fscss" / "engine"


def package_dir() -> Path:
    return cache_root() / "node_modules" / PACKAGE_NAME


def engine_bin() -> Path:
    return package_dir() / "bin" / "fscss.js"


def legacy_engine_bin() -> Path:
    """Locate the old bundled engine for source-tree and upgrade compatibility."""
    return Path(__file__).parent / "_vendor" / "xfscss" / "bin" / "fscss.js"


def resolve_engine_bin() -> Path:
    """Resolve the managed npm engine, falling back to an old bundled copy."""
    managed = engine_bin()
    if managed.is_file():
        return managed
    legacy = legacy_engine_bin()
    if legacy.is_file():
        return legacy
    raise EngineError(
        "The FSCSS engine is not installed. Run 'fscss engine install' "
        f"to install {PACKAGE_NAME}@{DEFAULT_ENGINE_VERSION}."
    )


def installed_version() -> str | None:
    metadata = package_dir() / "package.json"
    if not metadata.is_file():
        return None
    try:
        data = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = data.get("version")
    return str(version) if version else None


def find_npm() -> str | None:
    override = os.environ.get("FSCSS_NPM")
    if override:
        return override
    for name in ("npm", "npm.cmd", "npm.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def engine_status() -> dict[str, str | bool | None]:
    managed_version = installed_version()
    managed_bin = engine_bin()
    legacy = legacy_engine_bin()
    if managed_version and managed_bin.is_file():
        source = "npm"
        path = managed_bin
        version = managed_version
        installed = True
    elif legacy.is_file():
        source = "legacy-vendored"
        path = legacy
        version = _read_legacy_version()
        installed = True
    else:
        source = None
        path = managed_bin
        version = None
        installed = False
    return {
        "installed": installed,
        "version": version,
        "source": source,
        "path": str(path),
        "npm": find_npm(),
    }


def _read_legacy_version() -> str | None:
    metadata = legacy_engine_bin().parents[1] / "package.json"
    try:
        return str(json.loads(metadata.read_text(encoding="utf-8")).get("version"))
    except (OSError, ValueError, AttributeError):
        return None


def install_engine(version: str = DEFAULT_ENGINE_VERSION) -> str:
    """Install a specific npm release. Network access occurs only here."""
    if not _VERSION_RE.fullmatch(version):
        raise EngineError(
            "Invalid engine version. Use a version such as 1.2.7 or the tag 'latest'."
        )
    npm = find_npm()
    if not npm:
        raise EngineError(
            "npm was not found. Install Node.js 20+ (which includes npm), "
            "then run 'fscss engine install' again."
        )

    root = cache_root()
    root.mkdir(parents=True, exist_ok=True)
    command = [
        npm,
        "install",
        "--prefix",
        str(root),
        f"{PACKAGE_NAME}@{version}",
        "--no-audit",
        "--no-fund",
        "--ignore-scripts",
    ]
    try:
        if os.name == "nt":
            completed = subprocess.run(
                subprocess.list2cmdline(command),
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
        else:
            completed = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
    except OSError as exc:
        raise EngineError(f"Could not run npm: {exc}") from exc

    if completed.returncode != 0:
        detail = (completed.stdout or "").strip()
        raise EngineError(
            f"npm could not install {PACKAGE_NAME}@{version}."
            + (f"\n{detail}" if detail else "")
        )

    actual = installed_version()
    if not engine_bin().is_file() or not actual:
        raise EngineError(
            "npm completed, but the FSCSS CLI was not found in the install directory."
        )
    return actual
