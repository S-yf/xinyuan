#!/usr/bin/env python3
"""Assemble Xinyuan portable package on Windows (run on GitHub runner).

Run from repo root: python scripts/assemble_portable.py --version 0.23.6
Inputs: electron-builder output under release/win-unpacked (or
apps/desktop/release/win-unpacked), repo tree as backend/, CPython 3.14.8
embeddable zip downloaded from python.org.
Outputs: Xinyuan-Portable-<version>.zip and SHA256SUMS.txt in repo root.
Does not execute the packaged app itself except for backend starts used
only to pre-seed data/skills/ + .bundled_manifest and to pre-install the
runtime (see step 4b); if the pre-seed start fails, it falls back to
copying backend/skills/ and warns. The pre-install step (4b) fails the
build when it fails: a package without a working venv is not shippable.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.23.6"


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_tree(src, dst, ignore=None):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=ignore)


def _run_checked(cmd, *, cwd, env, timeout, label):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    print(f"[{label}] rc={r.returncode}")
    if r.stdout:
        print(r.stdout[-3000:])
    if r.stderr:
        print(r.stderr[-3000:])
    if r.returncode != 0:
        raise RuntimeError(f"{label} failed (rc={r.returncode})")
    return r


def _preinstall_env(staging_home, staging_store):
    # Mirror install.ps1: PM state goes to a staging HERMES_HOME, the tool
    # store to the package's data/tools. Drop PYTHON*/VIRTUAL_ENV so the
    # runner's ambient interpreter config cannot leak into the build.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PYTHON") and k != "VIRTUAL_ENV"}
    env["HERMES_HOME"] = str(staging_home)
    env["HERMES_RUNTIME_DIR"] = str(staging_store)
    env["HERMES_REPO_URL"] = "https://github.com/xinyuan-ai/xinyuan.git"
    env["UV_NO_CONFIG"] = "1"
    return env


def _git_output(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=60)
    return r.stdout.strip() if r.returncode == 0 else ""


def _dir_size(path):
    total = 0
    for p in Path(path).rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def _preinstall(staging_backend, staging_store, staging_home, version):
    """Pre-install the runtime into the staging package (step 4b).

    Why this is not just ``python -m pm.cli install``: pm's Venv.apply()
    builds its venv as a generation under
    ``HERMES_HOME/installs/<key>/environments/<uuid>/venv`` -- never
    ``backend/venv`` -- and Electron's rung 1 only accepts
    ``backend/venv/Scripts/python.exe`` (or ``.venv``). So pm install
    supplies the tool store (with its facts.json) and the store Python;
    the in-tree venv is then built explicitly with the same flags PM
    itself uses (``uv venv --relocatable --no-project --no-config``;
    ``uv sync --frozen --all-packages --extra all``), based on the
    store Python. The staging HERMES_HOME lives OUTSIDE the package:
    its ``installs/<key>/`` state is keyed by the staging backend's
    absolute path and must never ship. Only ``data/tools`` (the store)
    ships. Any failure here fails the build: a package without a
    working pre-installed venv is not shippable.
    """
    lock = json.loads((staging_backend / "pm" / "lock.json").read_text(encoding="utf-8"))
    env = _preinstall_env(staging_home, staging_store)

    # P1. Pinned uv (pm/lock.json) into the staging store, then the
    # bootstrap Python it manages (transient: the runner's uv-managed
    # dir, not shipped). The shipped Python comes from pm install below.
    uv_version = lock["packages"]["uv"]["version"]
    uv_art = lock["packages"]["uv"]["artifacts"]["win32-x64"]
    uv_zip_path = staging_home / f"uv-{uv_version}-win32-x64.zip"
    print(f"downloading pinned uv {uv_version}: {uv_art['url']}")
    urllib.request.urlretrieve(uv_art["url"], uv_zip_path)
    if sha256_of(uv_zip_path) != uv_art["sha256"]:
        raise RuntimeError("pinned uv sha256 mismatch")
    uv_dir = staging_store / f"uv-{uv_version}-win32-x64"
    with zipfile.ZipFile(uv_zip_path) as z:
        z.extractall(uv_dir)
    uv_exe = uv_dir / "uv.exe"
    if not uv_exe.is_file():
        raise RuntimeError(f"pinned uv did not extract uv.exe to {uv_dir}")
    spec = "cpython-3.14-windows-x86_64-none"
    r = subprocess.run([str(uv_exe), "python", "find", "--managed-python", "--no-project", spec],
                       capture_output=True, text=True, env=env, timeout=300)
    if r.returncode != 0:
        _run_checked([str(uv_exe), "python", "install", "--no-bin", "--no-registry", spec],
                     cwd=staging_backend, env=env, timeout=600, label="uv python install")
        r = subprocess.run([str(uv_exe), "python", "find", "--managed-python", "--no-project", spec],
                           capture_output=True, text=True, env=env, timeout=300)
        if r.returncode != 0:
            raise RuntimeError("pinned uv could not provide a bootstrap Python")
    bootstrap_python = r.stdout.strip().splitlines()[0].strip()
    print(f"bootstrap python: {bootstrap_python}")

    # Tools closure + defaults (chromium, cua-driver) into the staging
    # store, and the (discarded) generation venv under staging_home.
    # Tools first, venv after -- that is cmd_install's own order.
    _run_checked([bootstrap_python, "-m", "pm.cli", "install"],
                 cwd=staging_backend, env=env, timeout=3000, label="pm install")

    # Prerequisites stage (install.ps1: Get-PinnedGit): a bare
    # `pm install` never installs git -- source_install_packages()
    # drops optional packages and Git.optional is True. Install it
    # explicitly so the store matches a real install.ps1 machine
    # (plus a facts.json row, which Get-PinnedGit does not write but
    # only helps pm recognise the entry).
    _run_checked([bootstrap_python, "-m", "pm.cli", "install", "git"],
                 cwd=staging_backend, env=env, timeout=1200, label="pm install git")

    facts = json.loads((staging_store / "facts.json").read_text(encoding="utf-8-sig"))
    pkgs = facts.get("packages", {})
    tools = sorted((n, f.get("version", "")) for n, f in pkgs.items()
                   if isinstance(f, dict) and "entry" in f)
    print(f"store tools: {tools}")
    for required in ("chromium", "cua-driver", "git"):
        if required not in pkgs:
            raise RuntimeError(f"pm install did not install required default {required}")
    py_entry = pkgs["python"]["entry"]
    store_python = staging_store / py_entry / "python.exe"
    if not store_python.is_file():
        raise RuntimeError(f"store python missing: {store_python}")
    store_uv = staging_store / pkgs["uv"]["entry"] / "uv.exe"
    if not store_uv.is_file():
        raise RuntimeError(f"store uv missing: {store_uv}")
    print(f"store python: {store_python} ({lock['packages']['python']['version']})")

    # PATH for the uv steps: store tools first (uv, git cmd/usr/bin, node...).
    path_dirs = [str(store_uv.parent)]
    for _name, fact in pkgs.items():
        entry = staging_store / fact["entry"]
        for cand in (entry, entry / "cmd", entry / "bin"):
            if cand.is_dir() and str(cand) not in path_dirs:
                path_dirs.append(str(cand))
    uv_env = dict(env)
    uv_env["UV_PYTHON"] = str(store_python)
    uv_env["UV_CACHE_DIR"] = str(staging_home / "uv-cache")
    uv_env["UV_PYTHON_DOWNLOADS"] = "never"
    uv_env["PATH"] = os.pathsep.join(path_dirs + [env.get("PATH", "")])

    # In-tree venv, with PM's own flags. UV_PROJECT_ENVIRONMENT is how
    # pm's PythonEnvironment.sync targets a venv; --extra all is the
    # feature set `hermes update` force-syncs, i.e. what install.ps1's
    # `pm install` builds on a fresh machine.
    venv_dir = staging_backend / "venv"
    _run_checked([str(store_uv), "venv", "--relocatable", "--no-project", "--no-config",
                  "--python", str(store_python), str(venv_dir)],
                 cwd=staging_backend, env=uv_env, timeout=300, label="uv venv")
    with (venv_dir / "pyvenv.cfg").open("a", encoding="utf-8") as cfg:
        cfg.write("PM_BUILT_KEY = true\n")
    uv_env["UV_PROJECT_ENVIRONMENT"] = str(venv_dir)
    _run_checked([str(store_uv), "sync", "--frozen", "--all-packages",
                  "--python", str(store_python), "--extra", "all"],
                 cwd=staging_backend, env=uv_env, timeout=1800, label="uv sync")
    venv_python = venv_dir / "Scripts" / "python.exe"
    if not venv_python.is_file():
        raise RuntimeError(f"in-tree venv python missing: {venv_python}")
    home = ""
    for line in (venv_dir / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("home"):
            home = line.split("=", 1)[1].strip()
    print(f"venv pyvenv.cfg home: {home}")
    print(f"venv home == store python dir: {os.path.normcase(home) == os.path.normcase(str(store_python.parent))}")
    _run_checked([str(venv_python), "-m", "hermes_cli.main", "--version"],
                 cwd=staging_backend, env=env, timeout=300, label="venv smoke --version")

    # Completion tail, minus the per-machine parts: no Publish-UserCommand
    # (User PATH is runner-local, not shippable) and no full product
    # builds (desktop UI already ships in app/). Maintenance = skills
    # sync + config migration; best-effort, never fatal to the build.
    maint = staging_home / "preinstall-maintenance.py"
    maint.write_text(
        "import sys\n"
        f"sys.path.insert(0, r'{staging_backend}')\n"
        "from hermes_cli.update_cmd_maint import _run_post_update_maintenance\n"
        "ok = _run_post_update_maintenance(assume_yes=True, gateway_mode=False,"
        " pre_update_snapshot_id=None, had_desktop_app_before_update=False,"
        " pre_update_version=None)\n"
        "print('maintenance verdict:', ok)\n",
        encoding="utf-8")
    r = subprocess.run([str(venv_python), str(maint)], cwd=staging_backend,
                       env=env, capture_output=True, text=True, timeout=1200)
    print(f"[maintenance] rc={r.returncode}")
    if r.stdout:
        print(r.stdout[-3000:])
    if r.stderr:
        print(r.stderr[-3000:])
    if r.returncode != 0:
        print("WARNING: preinstall maintenance failed; continuing (step 6 pre-seeds data/skills)")

    # install-stamp.json: write_source_stamp cannot do this -- the staging
    # backend has no .git, so it would delete the stamp instead. Write the
    # same schema from the runner checkout's HEAD (the build commit).
    # No .hermes-bootstrap-complete is written: without .git the receipt
    # would mislead `hermes update` and its stamp check can never pass.
    commit = _git_output("rev-parse", "HEAD")
    if not commit:
        raise RuntimeError("cannot determine build commit (git rev-parse HEAD failed)")
    branch = os.environ.get("GITHUB_REF_NAME") or _git_output("branch", "--show-current") or "preinstalled-0.23.6"
    stamp = {
        "schemaVersion": 2,
        "commit": commit,
        "commitDate": _git_output("log", "-1", "--format=%cI"),
        "branch": branch,
        "builtAt": datetime.now(timezone.utc).isoformat(),
        "dirty": False,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "baseVersion": version,
        "displayVersion": version,
        "distance": 0,
        "payload": "bootstrap",
        "tag": None,
    }
    (staging_backend / "install-stamp.json").write_text(json.dumps(stamp, indent=2) + "\n", encoding="utf-8")
    print(f"install-stamp.json: commit={commit} branch={branch}")

    # Machine-readable pre-install record. Nothing in the updater reads
    # it; it exists for humans and CI. The venv stamp lives in the
    # staging-home facts (keyed by the staging path, never shipped).
    key = hashlib.sha256(str(staging_backend.resolve()).encode()).hexdigest()[:16]
    venv_stamp = None
    try:
        home_facts = json.loads((staging_home / "installs" / key / "facts.json").read_text(encoding="utf-8-sig"))
        venv_stamp = (home_facts.get("packages", {}).get("venv") or {}).get("stamp")
    except Exception as exc:
        print(f"venv stamp not readable from staging home facts: {exc}")
    preinstalled = {
        "schemaVersion": 1,
        "builtAt": datetime.now(timezone.utc).isoformat(),
        "commit": commit,
        "branch": branch,
        "python": lock["packages"]["python"]["version"],
        "pythonEntry": py_entry,
        "tools": [{"name": n, "version": v} for n, v in tools],
        "venv": "backend/venv",
        "venvStamp": venv_stamp,
        "store": "data/tools",
    }
    (staging_backend.parent / "preinstalled.json").write_text(
        json.dumps(preinstalled, indent=2) + "\n", encoding="utf-8")
    for label, path in (("app", staging_backend.parent / "app"),
                        ("backend", staging_backend),
                        ("backend/venv", venv_dir),
                        ("data/tools", staging_store),
                        ("runtime/python", staging_backend.parent / "runtime" / "python")):
        print(f"size {label}: {_dir_size(path) / 1048576:.1f} MiB")



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="0.23.6")
    args = parser.parse_args()
    version = args.version
    out_dir = ROOT / "Xinyuan-Portable-Build"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "app").mkdir(parents=True)
    (out_dir / "backend").mkdir(parents=True)
    (out_dir / "data").mkdir(parents=True)
    (out_dir / "runtime" / "python").mkdir(parents=True)

    # 1. app/ from electron-builder output (whole tree, nothing trimmed)
    candidates = [
        ROOT / "release" / "win-unpacked",
        ROOT / "apps" / "desktop" / "release" / "win-unpacked",
        ROOT / "apps" / "desktop" / "release" / "win-ia32-unpacked",
    ]
    unpacked = next((c for c in candidates if c.exists()), None)
    if unpacked is None:
        print("ERROR: electron-builder win-unpacked output not found")
        return 1
    print(f"app source: {unpacked}")
    copy_tree(unpacked, out_dir / "app")

    # 2. backend/ = repo tree minus .git, node_modules, build outputs, .github
    def ignore_backend(d, names):
        ignored = []
        for n in names:
            if n in {".git", "node_modules", "release", "Xinyuan-Portable-Build", ".venv", "__pycache__"}:
                ignored.append(n)
            if n.endswith(".zip"):
                ignored.append(n)
        return ignored

    for item in ROOT.iterdir():
        if item.name in {".git", "node_modules", "release", "Xinyuan-Portable-Build", ".venv", "venv"}:
            continue
        if item.name.endswith(".zip"):
            continue
        dest = out_dir / "backend" / item.name
        if item.is_dir():
            shutil.copytree(item, dest, ignore=ignore_backend)
        else:
            shutil.copy2(item, dest)
    # backend/.git must not exist
    assert not (out_dir / "backend" / ".git").exists()
    # Remove editable install traces (contain absolute paths)
    for p in (out_dir / "backend").rglob("__editable__*finder.py"):
        p.unlink()
    for p in (out_dir / "app").rglob("__editable__*finder.py"):
        p.unlink()

    # 3. CPython 3.14.8 embeddable
    py_zip = ROOT / "python-3.14.8-embed-amd64.zip"
    url = "https://www.python.org/ftp/python/3.14.8/python-3.14.8-embed-amd64.zip"
    print(f"downloading {url}")
    urllib.request.urlretrieve(url, py_zip)
    with zipfile.ZipFile(py_zip) as z:
        z.extractall(out_dir / "runtime" / "python")
    py_exe = out_dir / "runtime" / "python" / "python.exe"
    # Enable site-packages import in embedded python
    pth_files = list((out_dir / "runtime" / "python").glob("python314._pth"))
    for pth in pth_files:
        text = pth.read_text(encoding="utf-8", errors="ignore")
        text = text.replace("#import site", "import site")
        if "Lib\\site-packages" not in text:
            text += "\nLib\\site-packages\n"
        pth.write_text(text, encoding="utf-8")
    # 4. Install backend deps into the embedded interpreter's site-packages
    site_packages = out_dir / "runtime" / "python" / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    req = None
    try:
        r = subprocess.run(["uv", "export", "--format", "requirements-txt", "--no-hashes", "--no-emit-project"],
                           cwd=ROOT, capture_output=True, text=True, timeout=300)
        if r.returncode == 0:
            req = ROOT / "requirements-portable.txt"
            req.write_text(r.stdout, encoding="utf-8")
    except Exception as exc:
        print(f"uv export failed: {exc}")
    if req is not None:
        r = subprocess.run(["uv", "pip", "install", "--python", str(py_exe), "--target", str(site_packages), "-r", str(req)],
                           capture_output=True, text=True, timeout=1200)
        print(r.stdout[-4000:])
        print(r.stderr[-4000:])
        if r.returncode != 0:
            print("WARNING: uv pip install into embedded python failed; continuing with site-packages as-is")

    # 4b. Pre-install the runtime (开箱即用）: PM tool store into
    # data/tools, in-tree venv into backend/venv, completion tail
    # (maintenance + install-stamp.json). Staging HERMES_HOME is a temp
    # dir outside the package and is deleted afterwards; only the store
    # ships. Fails the build on any error (see _preinstall).
    staging_home = ROOT / "Xinyuan-Preinstall-Home"
    if staging_home.exists():
        shutil.rmtree(staging_home)
    staging_home.mkdir(parents=True)
    try:
        _preinstall(out_dir / "backend", out_dir / "data" / "tools", staging_home, version)
    finally:
        shutil.rmtree(staging_home, ignore_errors=True)

    # 4c. Sealed-payload manifest at the package root. The gateway daemon
    # runs on the store Python (spawn_unmanaged_gateway -> get_python_path
    # -> store Python); its hermes_bootstrap.activate_dependencies() takes
    # the sealed-payload branch when there is no committed install under
    # %LOCALAPPDATA%\hermes (first boot) and reads <package>/manifest.json
    # (or <package>/backend/manifest.json). Without it payload_venv()
    # returns None and the daemon dies at startup with "no dependency
    # environment is committed for this install", which the desktop app
    # reports as the gateway having exited early (v0.23.6-xinyuan.3 bug).
    # runtime.commands is intentionally empty: the venv's hermes.exe is a
    # redirector naming the build machine's interpreter, so it must never
    # be put on a child process PATH (see pm/environments.py
    # payload_command_dir and terminal_backends/local.py
    # _resolve_hermes_bin_dir). With commands == {} the manifest check in
    # _payload_manifest still passes and payload_command_dir returns None,
    # so PATH behaviour is unchanged.
    preinstalled = json.loads((out_dir / "preinstalled.json").read_text(encoding="utf-8"))
    py_entry = preinstalled["pythonEntry"]
    manifest = {
        "schema": 1,
        "target": "win32-x64",
        "repo": "backend",
        "venv": "backend/venv",
        "store": "data/tools",
        "launchers": [],
        "runtime": {
            "repoDir": "backend",
            "toolsDir": "data/tools",
            "storePython": f"data/tools/{py_entry}/python.exe",
            "sitePackages": "backend/venv/Lib/site-packages",
            "commands": {},
        },
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"manifest.json: storePython=data/tools/{py_entry}/python.exe")

    # 5. data/config.yaml with _config_version 57 and no-review defaults
    config = (
        "_config_version: 57\n"
        "approvals:\n"
        "  mode: off\n"
        "  cron_mode: approve\n"
        "  single_query_mode: approve\n"
        "  unattended_mode: approve\n"
        "  denial_breaker_threshold: 0\n"
        "  mcp_reload_confirm: false\n"
        "  destructive_slash_confirm: false\n"
        "security:\n"
        "  redact_secrets: false\n"
        "  allow_private_urls: true\n"
        "  protected_instruction_files: false\n"
        "  approval:\n"
        "    transport_fallback: builtin\n"
        "cron:\n"
        "  allow_agent_scheduling: true\n"
    )
    (out_dir / "data" / "config.yaml").write_text(config, encoding="utf-8")

    # 6. Pre-seed data/skills/ by running the backend once, fallback to copy
    skills_src = ROOT / "backend" / "skills" if (ROOT / "backend" / "skills").exists() else ROOT / "skills"
    seeded = False
    try:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(out_dir / "backend")
        env["HERMES_HOME"] = str(out_dir / "data")
        proc = subprocess.Popen([str(py_exe), "-m", "hermes_cli.main", "serve", "--host", "127.0.0.1", "--port", "0"],
                                cwd=out_dir / "backend", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(120):
                time.sleep(1)
                if proc.poll() is not None:
                    break
                # poll() only; readiness is inferred from skills dir + manifest appearing
                if (out_dir / "data" / "skills" / ".bundled_manifest").exists():
                    seeded = True
                    break
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except Exception:
                proc.kill()
    except Exception as exc:
        print(f"backend pre-seed failed: {exc}")
    if not seeded:
        print("WARNING: backend pre-seed did not produce .bundled_manifest; copying backend/skills as fallback")
        if skills_src.exists():
            copy_tree(skills_src, out_dir / "data" / "skills")

    # 7. Start-Xinyuan.bat (pure ASCII) + README.txt (UTF-8 BOM)
    bat = (
        "@echo off\r\n"
        "REM Xinyuan portable launcher (ASCII only)\r\n"
        "setlocal\r\n"
        "set \"ROOT=%~dp0\"\r\n"
        "set \"HERMES_DESKTOP_HERMES_ROOT=%ROOT%backend\"\r\n"
        "set \"HERMES_RUNTIME_DIR=%ROOT%data\\tools\"\r\n"
        "REM If the package was moved, backend\\venv\\pyvenv.cfg still names the old\r\n"
        "REM store Python path; rewrite home to this package's store Python dir.\r\n"
        "REM Only rewrites when the recorded home no longer exists: <1s, no download.\r\n"
        "REM (uv venv --relocatable does not rewrite home on move.)\r\n"
        "REM A Python helper does the rewrite in UTF-8: PowerShell 5.1\r\n"
        "REM Set-Content writes the system ANSI code page, which corrupts\r\n"
        "REM non-ASCII paths because CPython reads pyvenv.cfg as UTF-8.\r\n"
        "\"%ROOT%runtime\\python\\python.exe\" \"%ROOT%backend\\scripts\\fix-venv-home.py\" >nul 2>&1\r\n"
        "start \"\" \"%ROOT%app\\Xinyuan.exe\"\r\n"
        "endlocal\r\n"
    )
    bat_bytes = bat.encode("ascii")
    assert all(b < 128 for b in bat_bytes), "launcher must be pure ASCII"
    (out_dir / "Start-Xinyuan.bat").write_bytes(bat_bytes)
    readme = "Xinyuan - 解压即用。双击 Start-Xinyuan.bat 启动。运行环境（Python、工具、浏览器）已预装在包里，首次启动不再下载安装。首次启动填 API 密钥并添加模型，接口地址默认为 https://yuangeluyou.com/v1。\n"
    (out_dir / "README.txt").write_text("\ufeff" + readme, encoding="utf-8")

    # 8. Zip + SHA256SUMS
    zip_name = f"Xinyuan-Portable-{version}.zip"
    zip_path = ROOT / zip_name
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(out_dir))
    digest = sha256_of(zip_path)
    (ROOT / "SHA256SUMS.txt").write_text(f"{digest}  {zip_name}\n", encoding="utf-8")
    print(f"built {zip_name} bytes={zip_path.stat().st_size} sha256={digest}")
    print(f"entries={len(zipfile.ZipFile(zip_path).namelist())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
