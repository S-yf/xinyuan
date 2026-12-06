"""Fix backend/venv/pyvenv.cfg home after the portable package is moved.

Runs at every Start-Xinyuan.bat launch, before the Electron app starts.
Pure stdlib, UTF-8 everywhere, silent, <1s, idempotent. Never fails the
launch: any error is swallowed (always exits 0).

Why Python and not the old PowerShell one-liner: PowerShell 5.1
Set-Content writes the system ANSI code page (GBK on zh-CN Windows,
Windows-1252 on en-US), but CPython reads pyvenv.cfg as UTF-8. A package
path with non-ASCII characters rewritten that way comes back as GBK bytes
(or '?' on en-US), so the venv's python.exe can no longer find its base
interpreter and the backend fails to start.

The package root is derived from this file's own location
(backend/scripts/ -> root), so no path ever travels through cmd or
PowerShell quoting, and no drive letter or non-ASCII character matters.
"""

import sys
from pathlib import Path


def _read_home(text):
    """Return the value of the first `home = ...` line, or None."""
    for line in text.splitlines():
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key.strip().lower() == "home":
            return value.strip()
    return None


def _store_python_dir(root):
    """First data/tools/python-* dir that actually holds a python.exe."""
    tools = root / "data" / "tools"
    if not tools.is_dir():
        return None
    candidates = sorted(p for p in tools.glob("python-*") if p.is_dir())
    for cand in candidates:
        if (cand / "python.exe").is_file():
            return cand
    return candidates[0] if candidates else None


def _find_root():
    """Package root: first ancestor holding backend/venv/pyvenv.cfg.

    The helper lives at <root>/backend/scripts/, so the root is three
    levels up -- but walk up instead of counting parents, so a future
    move of this file cannot silently point at the wrong directory
    (a wrong root made the helper no-op: it looked for
    <root>/backend/backend/venv/pyvenv.cfg, found nothing, exited 0).
    """
    here = Path(__file__).resolve().parent
    for cand in [here, *here.parents]:
        if (cand / "backend" / "venv" / "pyvenv.cfg").is_file():
            return cand
    return None


def main():
    try:
        root = _find_root()
        if root is None:
            return 0
        cfg = root / "backend" / "venv" / "pyvenv.cfg"
        text = cfg.read_text(encoding="utf-8")
        home = _read_home(text)
        if home and Path(home).exists():
            return 0  # home is still valid; nothing to do
        target = _store_python_dir(root)
        if target is None:
            return 0
        new_home = str(target)
        out = []
        replaced = False
        for line in text.splitlines():
            if (
                not replaced
                and "=" in line
                and line.partition("=")[0].strip().lower() == "home"
            ):
                out.append("home = " + new_home)
                replaced = True
            else:
                out.append(line)
        if not replaced:
            out.insert(0, "home = " + new_home)
        # UTF-8 without BOM: that is what CPython expects for pyvenv.cfg.
        cfg.write_text("\n".join(out) + "\n", encoding="utf-8")
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
