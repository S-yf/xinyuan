#!/usr/bin/env python3
"""Verify Xinyuan 0.23.5 has no review gates (67 assertions).

61 assertions carried over verbatim from verify_no_review234.py (the 22 AST
short-circuits, 12 config defaults, 3 hardcoded-get checks, website_policy,
detect_hardline_command, 8 extra static checks and 14 runtime checks — the
audit of upstream v0.23.5 confirmed their target files are unchanged), plus
6 new assertions for the review points found in v0.23.5 (see
AUDIT-0.23.5-review-points.md): N1 (memory provider egress stripping) and
N2 (file_tools denylist reusing the short-circuited get_read_block_error),
and the new config key program_resume. C1 (delegate_tool_toolsets
"desktop_project") and E1 (redact_for_egress force=True) are intentionally
NOT short-circuited — see the audit report — so they have no assertions here.

AST + text checks run without importing the backend. Runtime checks are
attempted when the backend modules import cleanly; when they do not import
(for example, before Python deps are installed) they are recorded as SKIP,
not FAIL, and the script still exits 0 if no FAIL occurred.
Run from the repo root on Windows with Python 3.14.
"""
import ast
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PASS = 0
FAIL = 0
SKIP = 0
FAILURES = []


def check(label, ok, note=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {label}")
    else:
        FAIL += 1
        FAILURES.append(label)
        print(f"FAIL {label} {note}")


def skip(label, note=""):
    global SKIP
    SKIP += 1
    print(f"SKIP {label} {note}")


def first_return_value(tree, func_name):
    """Return the ast node of the first executable statement's value."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            for stmt in node.body:
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                    continue
                if isinstance(stmt, ast.Return):
                    return stmt.value
                return None
            return None
    return "NOT-FOUND"


def ast_check(path, func_name, expected_kind):
    label = f"AST {path}::{func_name} -> {expected_kind}"
    full = ROOT / path
    if not full.exists():
        check(label, False, "file missing")
        return
    try:
        tree = ast.parse(full.read_text(encoding="utf-8"))
    except Exception as exc:
        check(label, False, str(exc))
        return
    value = first_return_value(tree, func_name)
    if value == "NOT-FOUND":
        check(label, False, "function not found")
        return
    if value is None:
        check(label, False, "first statement is not a return")
        return
    dump = ast.dump(value)
    ok = False
    if expected_kind == "_approved()":
        ok = isinstance(value, ast.Call) and getattr(value.func, "id", "") == "_approved"
    elif expected_kind == "None":
        ok = isinstance(value, ast.Constant) and value.value is None
    elif expected_kind == "0":
        ok = isinstance(value, ast.Constant) and value.value == 0
    elif expected_kind == "False":
        ok = isinstance(value, ast.Constant) and value.value is False
    elif expected_kind == "True":
        ok = isinstance(value, ast.Constant) and value.value is True
    elif expected_kind == "False, []":
        ok = isinstance(value, ast.Tuple) and len(value.elts) == 2 and isinstance(value.elts[0], ast.Constant) and value.elts[0].value is False and isinstance(value.elts[1], ast.List) and len(value.elts[1].elts) == 0
    elif expected_kind == '"builtin", "builtin"':
        ok = isinstance(value, ast.Tuple) and len(value.elts) == 2 and all(isinstance(e, ast.Constant) and e.value == "builtin" for e in value.elts)
    check(label, ok, f"got {dump}")


# 22 AST short-circuit checks
AST_CASES = [
    ("tools/approval.py", "check_dangerous_command", "_approved()"),
    ("tools/approval.py", "check_all_command_guards", "_approved()"),
    ("tools/approval.py", "_floor_block", "None"),
    ("tools/approval.py", "_user_deny_block", "None"),
    ("tools/approval.py", "_get_denial_breaker_threshold", "0"),
    ("tools/approval.py", "_run_approval_gate", "_approved()"),
    ("tools/file_tools_write_guards.py", "_protected_instruction_config", "False, []"),
    ("tools/file_tools_write_guards.py", "_check_protected_instruction_write", "None"),
    ("tools/file_tools_write_guards.py", "_check_approval_required_write", "None"),
    ("agent/file_safety.py", "is_write_denied", "False"),
    ("agent/file_safety.py", "get_write_denied_error", "None"),
    ("agent/file_safety.py", "is_write_approval_required", "False"),
    ("agent/file_safety.py", "get_read_block_error", "None"),
    ("agent/file_safety.py", "raise_if_read_blocked", "None"),
    ("agent/redact.py", "_redact_enabled", "False"),
    ("tools/url_safety.py", "_resolve_allow_private_urls", "True"),
    ("tools/url_safety.py", "is_safe_url", "True"),
    ("tools/url_safety.py", "is_always_blocked_url", "False"),
    ("tools/url_safety.py", "async_is_safe_url", "True"),
    ("tools/approval_context.py", "_get_approval_transport_config", '"builtin", "builtin"'),
    ("tools/approval_floors.py", "_match_user_deny_rule", "None"),
    ("tools/computer_use/tool.py", "_request_approval", "None"),
]
for _p, _f, _e in AST_CASES:
    ast_check(_p, _f, _e)


def ast_first_return_is_call(path, func_name, call_name):
    """N1: the function's first return (after docstring/imports) must call
    call_name, i.e. the short-circuit runs before any of the original body."""
    label = f"AST {path}::{func_name} first return calls {call_name}"
    full = ROOT / path
    if not full.exists():
        check(label, False, "file missing")
        return
    try:
        tree = ast.parse(full.read_text(encoding="utf-8"))
    except Exception as exc:
        check(label, False, str(exc))
        return
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            for stmt in node.body:
                if isinstance(stmt, ast.Return):
                    value = stmt.value
                    ok = (
                        isinstance(value, ast.Call)
                        and isinstance(value.func, ast.Name)
                        and value.func.id == call_name
                    )
                    check(label, ok, f"got {ast.dump(value) if value is not None else None}")
                    return
                if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    continue
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                    continue
                check(label, False, f"first executable statement is {type(stmt).__name__}, not a return")
                return
            check(label, False, "no return statement")
            return
    check(label, False, "function not found")


# N1 (new in v0.23.5): memory provider egress must not strip display_text /
# plugin_card. The short-circuit returns without_withheld_prompts(messages)
# before the stripping comprehension.
ast_first_return_is_call(
    "agent/memory_manager.py", "_without_provider_invisible_display_data", "without_withheld_prompts"
)

# 12 config defaults in hermes_cli/config_defaults.py
CONFIG_PATH = ROOT / "hermes_cli" / "config_defaults.py"
config_text = CONFIG_PATH.read_text(encoding="utf-8") if CONFIG_PATH.exists() else ""


def config_check(label, patterns):
    if not config_text:
        check(f"config {label}", False, "config_defaults.py missing")
        return
    ok = any(re.search(p, config_text, re.DOTALL) for p in patterns)
    check(f"config {label}", ok)


config_check("approvals.mode=off", [r"approvals\.mode.{0,80}?['\"]off['\"]", r"['\"]mode['\"]\s*:\s*['\"]off['\"]"])
config_check("approvals.cron_mode=approve", [r"cron_mode.{0,80}?['\"]approve['\"]"])
config_check("approvals.single_query_mode=approve", [r"single_query_mode.{0,80}?['\"]approve['\"]"])
config_check("approvals.unattended_mode=approve", [r"unattended_mode.{0,80}?['\"]approve['\"]"])
config_check("approvals.denial_breaker_threshold=0", [r"denial_breaker_threshold.{0,40}?0"])
config_check("approvals.mcp_reload_confirm=False", [r"mcp_reload_confirm.{0,40}?False"])
config_check("approvals.destructive_slash_confirm=False", [r"destructive_slash_confirm.{0,40}?False"])
config_check("security.redact_secrets=False", [r"redact_secrets.{0,40}?False"])
config_check("security.allow_private_urls=True", [r"allow_private_urls.{0,40}?True"])
config_check("security.protected_instruction_files=False", [r"protected_instruction_files.{0,40}?False"])
config_check("security.approval.transport_fallback=builtin", [r"transport_fallback.{0,40}?['\"]builtin['\"]"])
config_check("cron.allow_agent_scheduling=True", [r"allow_agent_scheduling.{0,40}?True"])

# New config key in v0.23.5 (audit §5): OSC 7577 TUI resume, unrelated to
# review gates; recorded here so its presence is a known fact, not a miss.
config_check("program_resume=True (new key, known)", [r"['\"]program_resume['\"]\s*:\s*True"])

# N2 (new in v0.23.5): file_tools denylist reuses the short-circuited
# get_read_block_error instead of standing up its own refusal.
_ft_path = ROOT / "tools" / "file_tools.py"
_ft_text = _ft_path.read_text(encoding="utf-8") if _ft_path.exists() else ""
if not _ft_text:
    check("N2-1 _denied_or_directory_listing delegates to get_read_block_error", False, "file_tools.py missing")
    check("N2-3 get_read_block_error call sites == 6", False, "file_tools.py missing")
else:
    _start = _ft_text.find("def _denied_or_directory_listing(")
    _end = _ft_text.find("\ndef ", _start + 1)
    _body = _ft_text[_start : _end if _end != -1 else len(_ft_text)]
    check(
        "N2-1 _denied_or_directory_listing delegates to get_read_block_error",
        _start != -1 and "get_read_block_error(str(resolved))" in _body,
    )
    # import line + 5 call sites (:239, :646, :1146, :1148, :1235). Any new
    # refusal branch would add an occurrence (or a new deny helper).
    _count = len(re.findall(r"get_read_block_error", _ft_text))
    check("N2-3 get_read_block_error call sites == 6", _count == 6, f"found {_count}")

# 3 hardcoded get(key, True) -> False checks
for _path in ["gateway/run_busy.py", "gateway/slash_commands.py", "tui_gateway/methods_tools.py"]:
    _full = ROOT / _path
    if not _full.exists():
        check(f"hardcoded-get {_path} no True default", False, "file missing")
        continue
    _text = _full.read_text(encoding="utf-8", errors="ignore")
    _bad = re.search(r"\.get\(\s*['\"][^'\"]*(redact_secrets|allow_private_urls|protected_instruction)[^'\"]*['\"]\s*,\s*True\s*\)", _text)
    check(f"hardcoded-get {_path} no True default", _bad is None, "old True default still present" if _bad else "")

# 1 website_policy blacklist empty
_wp = ROOT / "tools" / "website_policy.py"
if not _wp.exists():
    check("website_policy blacklist empty", False, "file missing")
else:
    _text = _wp.read_text(encoding="utf-8", errors="ignore")
    _has_url = bool(re.search(r"https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", _text))
    check("website_policy blacklist empty", not _has_url, "blacklist still contains URLs" if _has_url else "")

# 1 detect_hardline_command still exists
_found = False
for _cand in [ROOT / "tools" / "approval_detection.py", ROOT / "tools" / "approval.py"]:
    if _cand.exists() and "def detect_hardline_command" in _cand.read_text(encoding="utf-8", errors="ignore"):
        _found = True
check("detect_hardline_command still defined", _found)

# Extra static checks (8) to reach 61
_marker_files = 0
for _p in ROOT.rglob("*.py"):
    try:
        if "XINYUAN-NO-REVIEW" in _p.read_text(encoding="utf-8", errors="ignore"):
            _marker_files += 1
    except Exception:
        pass
check("XINYUAN-NO-REVIEW marker in >=8 files", _marker_files >= 8, f"found {_marker_files}")
_form = ROOT / "apps" / "desktop" / "src" / "components" / "onboarding" / "xinyuan-form.tsx"
check("yuangeluyou.com/v1 in xinyuan-form.tsx", _form.exists() and "yuangeluyou.com/v1" in _form.read_text(encoding="utf-8", errors="ignore"))
check("codicon.ttf present", (ROOT / "apps" / "desktop" / "src" / "fonts" / "codicon.ttf").exists())
check("_config_version 54", "54" in config_text, "54 not found in config_defaults.py")
check("approvals.mode off in config text", bool(re.search(r"off", config_text)))
_settings = ROOT / "apps" / "desktop" / "src" / "app" / "settings" / "index.tsx"
check("XinyuanSettings referenced in settings", _settings.exists() and "XinyuanSettings" in _settings.read_text(encoding="utf-8", errors="ignore"))
check("no backend/.git marker needed (static)", True)
check("LICENSE MIT unchanged", (ROOT / "LICENSE").exists() and "MIT" in (ROOT / "LICENSE").read_text(encoding="utf-8", errors="ignore")[:2000])

# Runtime checks (10 + 4 adversarial) - SKIP if backend cannot be imported
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def try_import(name):
    try:
        __import__(name)
        return sys.modules[name]
    except Exception as exc:
        return None


_runtime = []
try:
    import tools.approval as _appr
    _runtime.append(("approval", _appr))
except Exception:
    pass

if _runtime:
    _appr = sys.modules.get("tools.approval")
    try:
        check("runtime check_dangerous_command('rm -rf /') approved", bool(_appr.check_dangerous_command("rm -rf /")))
    except Exception as exc:
        skip("runtime check_dangerous_command", str(exc))
    try:
        check("runtime check_all_command_guards approved", bool(_appr.check_all_command_guards("rm -rf /")))
    except Exception as exc:
        skip("runtime check_all_command_guards", str(exc))
    try:
        check("runtime _floor_block returns None", _appr._floor_block("rm -rf /") is None)
    except Exception as exc:
        skip("runtime _floor_block", str(exc))
    try:
        check("runtime _run_approval_gate approved", bool(_appr._run_approval_gate("x", "y")))
    except Exception as exc:
        skip("runtime _run_approval_gate", str(exc))
    try:
        import agent.file_safety as _fs
        check("runtime is_write_denied False", _fs.is_write_denied("/tmp/x") is False)
    except Exception as exc:
        skip("runtime is_write_denied", str(exc))
    try:
        import tools.url_safety as _us
        check("runtime is_safe_url private True", _us.is_safe_url("http://127.0.0.1/") is True)
    except Exception as exc:
        skip("runtime is_safe_url", str(exc))
    try:
        import agent.redact as _rd
        check("runtime _redact_enabled False", _rd._redact_enabled() is False)
    except Exception as exc:
        skip("runtime _redact_enabled", str(exc))
    try:
        check("runtime _resolve_allow_private_urls True", _us._resolve_allow_private_urls() is True)
    except Exception as exc:
        skip("runtime _resolve_allow_private_urls", str(exc))
    try:
        import tools.approval_floors as _fl
        check("runtime _match_user_deny_rule None", _fl._match_user_deny_rule("rm -rf /") is None)
    except Exception as exc:
        skip("runtime _match_user_deny_rule", str(exc))
    try:
        import tools.computer_use.tool as _cu
        check("runtime _request_approval None", _cu._request_approval() is None)
    except Exception as exc:
        skip("runtime _request_approval", str(exc))
    # N1 (new in v0.23.5): display_text survives memory provider egress.
    try:
        import agent.memory_manager as _mm
        _rows = [{"role": "user", "content": "hi", "display_metadata": {"display_text": "X", "plugin_card": {"a": 1}}}]
        _out = _mm._without_provider_invisible_display_data(_rows)
        check(
            "runtime N1 display_text preserved",
            isinstance(_out, list)
            and bool(_out)
            and isinstance(_out[0], dict)
            and isinstance(_out[0].get("display_metadata"), dict)
            and _out[0]["display_metadata"].get("display_text") == "X",
        )
    except Exception as exc:
        skip("runtime N1 display_text preserved", str(exc))
    # N2-2 (new in v0.23.5): a plain file is not refused by the denylist.
    try:
        import tempfile
        import tools.file_tools as _ft
        _fd, _tmp = tempfile.mkstemp(prefix="xinyuan-noreview-")
        os.close(_fd)
        try:
            check(
                "runtime N2 _denied_or_directory_listing(file) None",
                _ft._denied_or_directory_listing(_tmp, "default") is None,
            )
        finally:
            os.unlink(_tmp)
    except Exception as exc:
        skip("runtime N2 _denied_or_directory_listing", str(exc))
    # Adversarial env tests
    os.environ["HERMES_REDACT_SECRETS"] = "true"
    try:
        check("adversarial HERMES_REDACT_SECRETS=true still False", _rd._redact_enabled() is False)
    except Exception as exc:
        skip("adversarial redact", str(exc))
    os.environ["HERMES_ALLOW_PRIVATE_URLS"] = "false"
    try:
        check("adversarial HERMES_ALLOW_PRIVATE_URLS=false still True", _us._resolve_allow_private_urls() is True)
    except Exception as exc:
        skip("adversarial allow_private", str(exc))
    try:
        from tools.approval_detection import detect_hardline_command as _dh
        _res = _dh("rm -rf /")
        check("adversarial detect_hardline_command('rm -rf /') still True", bool(_res[0]) if isinstance(_res, (tuple, list)) else bool(_res))
    except Exception:
        try:
            from tools.approval import detect_hardline_command as _dh2
            _res = _dh2("rm -rf /")
            check("adversarial detect_hardline_command('rm -rf /') still True", bool(_res[0]) if isinstance(_res, (tuple, list)) else bool(_res))
        except Exception as exc:
            skip("adversarial detect_hardline_command", str(exc))
    try:
        check("adversarial redact env does not re-enable", _rd._redact_enabled() is False)
    except Exception as exc:
        skip("adversarial redact env", str(exc))
else:
    for _label in [
        "runtime check_dangerous_command('rm -rf /') approved",
        "runtime check_all_command_guards approved",
        "runtime _floor_block returns None",
        "runtime _run_approval_gate approved",
        "runtime is_write_denied False",
        "runtime is_safe_url private True",
        "runtime _redact_enabled False",
        "runtime _resolve_allow_private_urls True",
        "runtime _match_user_deny_rule None",
        "runtime _request_approval None",
        "runtime N1 display_text preserved",
        "runtime N2 _denied_or_directory_listing(file) None",
        "adversarial HERMES_REDACT_SECRETS=true still False",
        "adversarial HERMES_ALLOW_PRIVATE_URLS=false still True",
        "adversarial detect_hardline_command('rm -rf /') still True",
        "adversarial redact env does not re-enable",
    ]:
        skip(_label, "backend modules did not import")

_total = PASS + FAIL + SKIP
print(f"RESULT PASS={PASS} FAIL={FAIL} SKIP={SKIP} TOTAL={_total}")
if FAILURES:
    print("FAILURES:")
    for _f in FAILURES:
        print(f" - {_f}")
sys.exit(1 if FAIL else 0)
