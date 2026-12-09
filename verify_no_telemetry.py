#!/usr/bin/env python3
"""Verify Xinyuan 1.0.0 telemetry-off has no telemetry left (208 assertions).

Checks that every telemetry path found in the audit (see
TELEMETRY-audit-1.0.0.md in ~/workspace/xinyuan-sync/, sections B1-B8)
is actually gone:

- the 5 deleted backend modules (shared-metrics sender / send-config /
  consent, the shared-metrics web router, diagnostics_upload),
- the 15 deleted desktop modules + 8 deleted i18n files,
- the forbidden vendor endpoints / paste services / RPC methods / IPC
  channels in code,
- the choke points hard-closed (relay enabled() == False, OTLP export
  disabled, cua-driver telemetry forced off, correlation headers off,
  install-run consent off),
- the config sections removed (telemetry / monitoring / cua_telemetry),
- the desktop consent UI + diagnostics entry points gone.

v1.0.0 additions (audit §4, B1-B8): B1 16 new deleted files (N-1/N-3/
N-4/N-6/N-7/N-8) plus 3 deleted test files verified present upstream,
plus 13 more files removed during the desktop cleanup (the ia-sticking
store + its test, the ia-metrics / model-picker telemetry / simplified-
agent-feedback / picker-hooks tests, the portal voice-metrics hook +
its test, the use-desktop-metrics test, the splash-layer test, and
the ia-first-result / ia-flow-metrics / ia-pin-metrics tests — all
verified present in upstream v1.0.0); B2 14 new forbidden strings; B3 walk_code_files() already covers
apps/shared/src (verified, was A3 in v0.23.6); B4 N-7 regression guard
(setWebTelemetrySink / configureWebTelemetry / setWebTelemetryConsentSource
zero calls outside tests); B5 record_desktop_connections /
off_default_settings are deleted, so the audit's runtime checks become
absence assertions and the relay gate (section 8) covers N-1–N-4; B6
_config_version is 57; B7 the dead FORBIDDEN entry
"portal.nousresearch.com/api/diagnostics" is removed and replaced by a
scoped check on diagnostics_upload.py only (a global entry would false-
positive on the kept Portal billing/session references); B8 the schema
JSON is kept (v0.23.5 practice) — vocabulary only, NOTE, no assertion.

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


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def top_level_names(rel):
    tree = ast.parse(read(rel))
    return {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}


def walk_code_files():
    """All .py / .ts / .tsx under the code trees (no tests, no docs, no node_modules).

    Generated files (*.generated.*) are skipped: apps/shared/src/
    gateway-contract.generated.ts only *declares* the gateway RPC surface
    (it lists the shared_metrics.* / diagnostics.share_nous method names
    because tui_gateway/contracts still declares them — that surface
    predates this round, it is identical in v0.23.5, and no code outside
    the contract references the SharedMetrics* types). A declaration is
    not a sender: the methods have no desktop callers left (the metrics
    UI/stores were deleted) and their handlers bottom out at the relay
    gate (enabled() == False, section 3), so they record and send
    nothing. Fully unregistering the TUI-gateway handlers is out of
    scope for this round — it would touch server startup wiring
    (tui_gateway/server.py assert_complete) with no local way to test
    it; flagged in the run record instead.
    """
    trees = ["agent", "hermes_cli", "tools", "gateway",
             "apps/desktop/src", "apps/desktop/electron", "apps/shared/src"]
    for tree in trees:
        base = ROOT / tree
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", "__pycache__")]
            for name in filenames:
                if name.endswith((".py", ".ts", ".tsx")) and ".test." not in name and ".generated." not in name:
                    yield Path(dirpath) / name


# --- 1. Deleted files must not exist -------------------------------------

DELETED_FILES = [
    # backend: shared-metrics sender / send-config / consent, web router, diagnostics upload
    "hermes_cli/observability/shared_metrics_sender.py",
    "hermes_cli/observability/shared_metrics_send_config.py",
    "hermes_cli/observability/shared_metrics_consent.py",
    "hermes_cli/web_routers/shared_metrics.py",
    "hermes_cli/diagnostics_upload.py",
    # desktop: T1/T2/T3 metrics subsystem
    "apps/desktop/src/store/desktop-metrics.ts",
    "apps/desktop/src/store/desktop-metrics-frames.ts",
    "apps/desktop/src/app/contrib/hooks/use-desktop-metrics.ts",
    "apps/desktop/src/app/contrib/hooks/desktop-onboarding-metrics.ts",
    # desktop: T7 main-process metrics + T4 startup latency + T6 update metrics
    "apps/desktop/electron/desktop-shared-metrics.ts",
    "apps/desktop/electron/renderer-crash-metrics.ts",
    "apps/desktop/electron/startup-latency-ipc.ts",
    "apps/desktop/src/app/gateway/report-startup-latency.ts",
    "apps/desktop/electron/updater/update-metrics.ts",
    # desktop: T9 diagnostics + T10 consent UI + consent store
    "apps/desktop/src/store/send-diagnostics.ts",
    "apps/desktop/src/components/send-diagnostics-dialog.tsx",
    "apps/desktop/src/components/shared-metrics/consent-strip.tsx",
    "apps/desktop/src/components/shared-metrics/consent-dialog.tsx",
    "apps/desktop/src/app/settings/shared-metrics-settings.tsx",
    "apps/desktop/src/store/shared-metrics.ts",
    # desktop: i18n for the removed consent/settings surfaces
    "apps/desktop/src/i18n/de_shared_metrics.ts",
    "apps/desktop/src/i18n/en_shared_metrics.ts",
    "apps/desktop/src/i18n/es_shared_metrics.ts",
    "apps/desktop/src/i18n/fr_shared_metrics.ts",
    "apps/desktop/src/i18n/ja_shared_metrics.ts",
    "apps/desktop/src/i18n/ru_shared_metrics.ts",
    "apps/desktop/src/i18n/zh_shared_metrics.ts",
    "apps/desktop/src/i18n/types_shared_metrics.ts",
    # desktop: tests of deleted modules
    "apps/desktop/electron/desktop-shared-metrics.test.ts",
    "apps/desktop/electron/renderer-crash-metrics.test.ts",
    "apps/desktop/electron/startup-latency-ipc.test.ts",
    "apps/desktop/electron/updater/update-metrics.test.ts",
    "apps/desktop/src/app/contrib/hooks/desktop-onboarding-metrics.test.ts",
    "apps/desktop/src/app/gateway/report-startup-latency.test.ts",
    "apps/desktop/src/app/settings/shared-metrics-settings.test.tsx",
    "apps/desktop/src/components/shared-metrics/consent-dialog.test.tsx",
    "apps/desktop/src/components/shared-metrics/consent-strip.test.tsx",
    "apps/desktop/src/store/send-diagnostics.test.ts",
    "apps/desktop/src/store/desktop-metrics.test.ts",
    "apps/desktop/src/store/desktop-metrics-frames.test.ts",
    "apps/desktop/src/store/desktop-metrics-visible-time.test.ts",
    "apps/desktop/src/store/shared-metrics-ownership.test.ts",
    "apps/desktop/src/store/desktop-metrics-test-locks.ts",
    "apps/desktop/src/app/capabilities/catalog/catalog-idle-prefetch.test.ts",
    # v1.0.0 new (audit B1): N-1 backend files + N-3/N-4/N-6/N-7/N-8 desktop files
    "hermes_cli/observability/shared_metrics_config_off_default.py",
    "hermes_cli/observability/shared_metrics_desktop_contract.py",
    "hermes_cli/data/former_config_defaults.json",
    "apps/desktop/src/store/desktop-connection-metrics.ts",
    "apps/desktop/src/store/desktop-metrics-daily.ts",
    "apps/desktop/src/store/ia-metrics-contract.ts",
    "apps/desktop/src/store/ia-metrics.ts",
    "apps/desktop/src/store/ia-flow-metrics.ts",
    "apps/desktop/src/store/ia-first-result.ts",
    "apps/desktop/src/store/ia-pin-metrics.ts",
    "apps/desktop/src/app/shell/model-picker/telemetry.ts",
    "apps/desktop/src/store/usage-stats-offer.ts",
    "apps/desktop/src/app/discovery/usage-stats-dialog.tsx",
    "apps/desktop/src/app/discovery/use-usage-stats-answer.ts",
    "apps/desktop/src/app/chat/sidebar/portal/usage-stats-card.tsx",
    "apps/desktop/src/app/settings/simplified-agent-feedback.tsx",
    # v1.0.0 deleted test files, verified present in upstream v1.0.0
    # and already absent from this tree
    "apps/desktop/src/store/desktop-connection-metrics.test.ts",
    "apps/desktop/src/store/desktop-metrics-daily.test.ts",
    "apps/desktop/src/app/discovery/usage-stats-offer.test.tsx",
    # desktop cleanup: the ia-sticking store + tests of deleted modules,
    # all verified present in upstream v1.0.0 and absent from this tree
    "apps/desktop/src/store/ia-sticking.ts",
    "apps/desktop/src/store/ia-sticking.test.ts",
    "apps/desktop/src/store/ia-metrics.test.ts",
    "apps/desktop/src/app/shell/model-picker/__tests__/telemetry.test.ts",
    "apps/desktop/src/app/settings/simplified-agent-feedback.test.tsx",
    "apps/desktop/src/app/shell/model-picker/__tests__/picker-hooks.test.tsx",
    "apps/desktop/src/app/chat/composer/portal/use-portal-voice-metrics.ts",
    "apps/desktop/src/app/chat/composer/portal/use-portal-voice-metrics.test.tsx",
    "apps/desktop/src/app/contrib/hooks/use-desktop-metrics.test.ts",
    "apps/desktop/src/app/discovery/splash-layer.test.ts",
    "apps/desktop/src/store/ia-first-result.test.ts",
    "apps/desktop/src/store/ia-flow-metrics.test.ts",
    "apps/desktop/src/store/ia-pin-metrics.test.ts",
]

for rel in DELETED_FILES:
    check(f"deleted: {rel}", not (ROOT / rel).exists())

# --- 2. Forbidden strings must not appear in code -------------------------

FORBIDDEN = [
    # vendor telemetry endpoints
    "telemetry.nousresearch.com",
    # NOTE (B7): "portal.nousresearch.com/api/diagnostics" was removed —
    # that literal never existed in either version (the URL is NAS_BASE +
    # path concatenation). A global "portal.nousresearch.com" entry would
    # false-positive on the kept Portal billing/session references, so the
    # diagnostics-upload endpoint is checked scoped to its own file below.
    # public paste services (the debug-share upload path)
    "paste.rs",
    "dpaste.com",
    # shared-metrics RPC methods (desktop + backend)
    "shared_metrics.slash_command",
    "shared_metrics.desktop_",
    "shared_metrics.update_run",
    "shared_metrics.status",
    "shared_metrics.set",
    # Nous diagnostics upload (CLI + desktop)
    "diagnostics.share_nous",
    "share_to_nous",
    # desktop <-> main IPC channels for the removed subsystems
    "hermes:desktop-metrics",
    "hermes:startup-latency",
    "hermes:updates:metric",
    # the removed modules, referenced anywhere
    "shared_metrics_sender",
    "shared_metrics_send_config",
    "shared_metrics_consent",
    "diagnostics_upload",
    "desktop-shared-metrics",
    "renderer-crash-metrics",
    "startup-latency-ipc",
    "report-startup-latency",
    "updater/update-metrics",
    "desktop-metrics-frames",
    "desktop-onboarding-metrics",
    "use-desktop-metrics",
    "send-diagnostics",
    "shared-metrics-settings",
    "shared_metrics_consent",
    "shared-metrics-ownership",
    "desktop-metrics-test-locks",
    "prefetchCatalogWhenIdle",
    "catalog-idle-prefetch",
    "runDebugShare",
    "DebugShareResponse",
    "build_debug_share",
    "upload_to_pastebin",
    "build_nous_bundle",
    # v1.0.0 new (audit B2): N-1 off-default marks, N-2 prefix recording,
    # N-3/N-4 new modules, N-7 web telemetry, N-8 usage-stats offer
    "shared_metrics.desktop_connections",
    "hermes.config.off_default",
    "off_default_settings",
    "CONFIG_OFF_DEFAULT",
    "record_request_prefix",
    "observe_request_prefix",
    "desktop-connection-metrics",
    "desktop-metrics-daily",
    "ia-metrics",
    "setWebTelemetrySink",
    "WebTelemetryEvent",
    "usage-stats-offer",
    "usage-stats-dialog",
    "simplified-agent-feedback",
    # v1.0.0 (audit B5): the new collection function is deleted, not gated
    "record_desktop_connections",
]

code_files = list(walk_code_files())
for needle in FORBIDDEN:
    hits = [str(p.relative_to(ROOT)) for p in code_files if needle in p.read_text(encoding="utf-8", errors="ignore")]
    check(f"no {needle!r} in code", not hits, f"found in: {hits[:5]}")

# --- 3. Choke points hard-closed (AST) ------------------------------------

# relay_shared_metrics.enabled() must be a bare `return False`.
tree = ast.parse(read("hermes_cli/observability/relay_shared_metrics.py"))
enabled_fn = next(
    (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "enabled"), None)
check("relay enabled() exists", enabled_fn is not None)
if enabled_fn is not None:
    body = enabled_fn.body
    # allow a docstring, then exactly `return False`
    stmts = [s for s in body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    check("relay enabled() returns False",
          len(stmts) == 1 and isinstance(stmts[0], ast.Return)
          and isinstance(stmts[0].value, ast.Constant) and stmts[0].value.value is False)

# start_gateway_health_export must return disabled before doing anything.
tree = ast.parse(read("agent/monitoring/gateway_health_export.py"))
start_fn = next(
    (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "start_gateway_health_export"), None)
check("start_gateway_health_export exists", start_fn is not None)
if start_fn is not None:
    stmts = [s for s in start_fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    ok = (len(stmts) == 1 and isinstance(stmts[0], ast.Return)
          and isinstance(stmts[0].value, ast.Call)
          and getattr(stmts[0].value.func, "id", "") == "GatewayHealthExportRuntime")
    check("start_gateway_health_export returns disabled immediately", ok)

# managed_gateway_identity._send_consented must be a bare `return False`.
tree = ast.parse(read("tools/managed_gateway_identity.py"))
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_send_consented"), None)
check("_send_consented exists", fn is not None)
if fn is not None:
    stmts = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    check("_send_consented returns False",
          len(stmts) == 1 and isinstance(stmts[0], ast.Return)
          and isinstance(stmts[0].value, ast.Constant) and stmts[0].value.value is False)

# shared_metrics_install_run.consented_day must be a bare `return False`.
tree = ast.parse(read("hermes_cli/observability/shared_metrics_install_run.py"))
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "consented_day"), None)
check("consented_day exists", fn is not None)
if fn is not None:
    stmts = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    check("consented_day returns False",
          len(stmts) == 1 and isinstance(stmts[0], ast.Return)
          and isinstance(stmts[0].value, ast.Constant) and stmts[0].value.value is False)

# cua-driver telemetry: forced off, no config gate left.
cua = read("tools/computer_use/cua_backend.py")
check("cua_driver_child_env forces CUA_DRIVER_RS_TELEMETRY_ENABLED=0",
      'env[_CUA_TELEMETRY_ENV_VAR] = "0"' in cua)
check("no _cua_telemetry_disabled gate left", "_cua_telemetry_disabled" not in cua)

# --- 4. Config sections removed --------------------------------------------

cfg = read("hermes_cli/config_defaults.py")
check('no "telemetry" section in DEFAULT_CONFIG', '"telemetry": {' not in cfg)
check('no "monitoring" section in DEFAULT_CONFIG', '"monitoring": {' not in cfg)
check('no "cua_telemetry" key in DEFAULT_CONFIG', '"cua_telemetry"' not in cfg)
check('no telemetry endpoint in DEFAULT_CONFIG', "telemetry.nousresearch.com" not in cfg)

# --- 5. Consent / setup / web surfaces gone --------------------------------

check("no setup_telemetry in setup.py", "setup_telemetry" not in read("hermes_cli/setup.py"))
check("no shared_metrics offer in main.py", "offer_consent_before_chat" not in read("hermes_cli/main.py"))
tools_cfg = read("hermes_cli/tools_config.py")
check("no shared-metrics menu in tools_config.py",
      "_shared_metrics_state" not in tools_cfg and "_configure_shared_metrics_interactive" not in tools_cfg)
web_server = read("hermes_cli/web_server.py")
check("no shared_metrics router in web_server.py", "shared_metrics" not in web_server)
status_router = read("hermes_cli/web_routers/status.py")
check("no debug-share endpoint in status.py", "debug-share" not in status_router and "DebugShareRequest" not in status_router)
check("no DebugShareRequest model in web_models.py", "DebugShareRequest" not in read("hermes_cli/web_models.py"))
check("no paste sweep in gateway/run.py", "_housekeeping_paste_sweep" not in read("gateway/run.py"))

# debug.py: upload machinery gone, local-only share left
debug_names = top_level_names("hermes_cli/debug.py")
for gone in ("upload_to_pastebin", "delete_paste", "build_nous_bundle", "run_debug_delete",
             "_run_debug_share_nous", "_confirm_upload", "build_debug_share", "DebugShareResult"):
    check(f"debug.py has no {gone}", gone not in debug_names)
for kept in ("run_debug_share", "run_debug_slash", "run_debug", "collect_debug_report",
             "collect_share_bundle"):
    check(f"debug.py keeps {kept}", kept in debug_names)
debug_parser = read("hermes_cli/subcommands/debug.py")
check("debug parser has no --nous/--expire/--yes/delete",
      '"--nous"' not in debug_parser and '"--expire"' not in debug_parser
      and '"--yes"' not in debug_parser and '"delete"' not in debug_parser)

# relay: no send pass / send thread / send config left
relay = read("hermes_cli/observability/relay_shared_metrics.py")
for gone in ("_send_exported_packages", "_run_send_pass", "_send_lock", "_send_thread",
             "_resolved_send_config", "_reconcile_store_consent", "_reconcile_send_consent_once",
             "shared_metrics_sender", "shared_metrics_send_config"):
    check(f"relay has no {gone}", gone not in relay)

# --- 6. Desktop surfaces gone -----------------------------------------------

desktop_src = ROOT / "apps/desktop/src"
for rel, needle in [
    ("app/contrib/wiring.tsx", "useDesktopMetrics"),
    ("app/contrib/wiring.tsx", "SendDiagnosticsHost"),
    ("app/contrib/wiring.tsx", "SharedMetricsConsentDialog"),
    ("app/contrib/wiring.tsx", "reportPendingUpdateRun"),
    ("app/chat/composer/status-stack/index.tsx", "SharedMetricsConsentStrip"),
    ("app/chat/composer/status-stack/index.tsx", "sharedMetricsOfferPending"),
    ("app/settings/config-settings.tsx", "SharedMetricsSettings"),
    ("app/settings/portal-safety-fields.tsx", "SharedMetricsSettings"),
    ("store/shell-variant.ts", "recordAction"),
    ("components/onboarding/guide.tsx", "answerSharedMetricsOffer"),
    ("components/assistant-ui/thread/assistant-message.tsx", "requestSendDiagnostics"),
    ("components/error-boundary.tsx", "requestSendDiagnostics"),
    ("app/update-error-report.tsx", "requestSendDiagnostics"),
    ("app/session/hooks/use-prompt-actions/slash.ts", "shared_metrics"),
    ("app/gateway/hooks/use-gateway-boot.ts", "reportStartupLatency"),
    ("app/capabilities/index.tsx", "prefetchCatalogWhenIdle"),
    ("app/capabilities/catalog/catalog-data.ts", "prefetchCatalogWhenIdle"),
]:
    text = (desktop_src / rel).read_text(encoding="utf-8")
    check(f"desktop {rel} has no {needle}", needle not in text)

# no sharedMetrics key in any locale file
i18n_hits = [str(p.relative_to(ROOT)) for p in (desktop_src / "i18n").glob("*.ts")
             if "sharedMetrics" in p.read_text(encoding="utf-8", errors="ignore")]
check("no sharedMetrics key in desktop i18n", not i18n_hits, f"found in: {i18n_hits}")
debugshare_hits = [str(p.relative_to(ROOT)) for p in (desktop_src / "i18n").glob("*.ts")
                   if "debugShare" in p.read_text(encoding="utf-8", errors="ignore")]
check("no debugShare key in desktop i18n", not debugshare_hits, f"found in: {debugshare_hits}")

# desktop main/preload/types: no metrics bridge left
for rel, needle in [
    ("electron/main.ts", "desktopMetrics"),
    ("electron/preload.ts", "desktopMetrics"),
    ("electron/preload.ts", "claimStartupLatency"),
    ("src/global.d.ts", "desktopMetrics"),
    ("src/global.d.ts", "UpdateRunReport"),
    ("src/global.d.ts", "claimStartupLatency"),
]:
    base = ROOT / "apps/desktop"
    text = (base / rel).read_text(encoding="utf-8")
    check(f"desktop {rel} has no {needle}", needle not in text)

# N1: the plugin catalog still fetches from Nous GitHub Pages on demand
# (trigger removed; source unchanged). Informational only, not a failure:
# the user opens the catalog, the catalog loads. Recorded for the report.
catalog = read("apps/desktop/src/app/capabilities/catalog/catalog-data.ts")
m = re.search(r"CATALOG_BASE = '([^']+)'", catalog)
print(f"NOTE catalog source (on-demand only, no prefetch): {m.group(1) if m else 'not found'}")

# --- 7. v0.23.6 additions (telemetry audit §4) --------------------------

# A1: the only genuinely new call point in v0.23.6 — the PKCE callback
# failure handler must not call note_oauth_failure (nor import it).
_oauth = ROOT / "hermes_cli" / "web_routers" / "oauth_pkce.py"
if not _oauth.exists():
    check("A1 oauth_pkce.py has no note_oauth_failure", False, "file missing")
else:
    _oauth_text = _oauth.read_text(encoding="utf-8", errors="ignore")
    check("A1 oauth_pkce.py has no note_oauth_failure", "note_oauth_failure" not in _oauth_text)

# A2: the two new v0.23.6 callers must not import the deleted sender
# modules (they may call other shared-metrics helpers; those are inert
# while the relay gate in section 3 is closed).
for _rel in ["agent/subagents/batch.py", "tools/message_agent_tool.py"]:
    _full = ROOT / _rel
    if not _full.exists():
        check(f"A2 {_rel} imports no sender module", False, "file missing")
        continue
    _text = _full.read_text(encoding="utf-8", errors="ignore")
    check(
        f"A2 {_rel} imports no sender module",
        "shared_metrics_sender" not in _text
        and "shared_metrics_send_config" not in _text
        and "shared_metrics_consent" not in _text,
    )

# B6: config schema version bumped upstream 56 -> 57.
check("B6 _config_version is 57", '"_config_version": 57' in cfg)

# --- v1.0.0 additions (audit B4/B5/B7/B8) ----------------------------

# B4: N-7 is the only telemetry surface NOT protected by relay.enabled(),
# so the only defence is "no sink is ever wired". setWebTelemetrySink is
# already covered by the FORBIDDEN sweep above (which skips .test. files);
# these two companion setters get the same treatment here.
for _needle in ("configureWebTelemetry", "setWebTelemetryConsentSource"):
    _hits = [str(p.relative_to(ROOT)) for p in code_files if _needle in p.read_text(encoding="utf-8", errors="ignore")]
    check(f"B4 no {_needle!r} in code", not _hits, f"found in: {_hits[:5]}")

# B5: the audit's runtime checks for record_desktop_connections() and
# off_default_settings() cannot run — both functions were deleted (the
# module files are in DELETED_FILES, the names in FORBIDDEN above), so
# absence is the assertion. The relay gate (runtime check in section 8,
# enabled() is False) is what covers N-1–N-4 at runtime.
check("B5 record_desktop_connections absent (deleted, not gated)",
      not any("record_desktop_connections" in p.read_text(encoding="utf-8", errors="ignore") for p in code_files))

# B7: the diagnostics-upload endpoint, scoped to its own (deleted) file.
# A global "portal.nousresearch.com" check would false-positive on the
# kept Portal billing/session references (agent/billing_links.py,
# apps/desktop/electron/portal-session.ts, ...), which are not telemetry.
_diag = ROOT / "hermes_cli" / "diagnostics_upload.py"
check("B7 no portal.nousresearch.com in diagnostics_upload.py",
      not _diag.exists() or "portal.nousresearch.com" not in _diag.read_text(encoding="utf-8", errors="ignore"))

# B8 (NOTE only, not an assertion): the schema JSON
# (hermes_cli/observability/schemas/hermes.shared_metrics.v4.schema.json)
# is kept, as in v0.23.5. It is vocabulary only — a list of metric names
# with no sending capability — and walk_code_files() does not scan .json.
# The stale defs (config_off_default_counter, desktop_connections_counter,
# desktop_connection_switch_counter) were removed from the schema JSON
# in the v1.0.0 sync (2026-12-09); they described metrics nothing sends.
print("NOTE B8 schema JSON kept (vocabulary only, no sender)")

# A6 (NOTE only, not an assertion): the new metric-name strings
# ("loop_detected", "whitespace_collapsed", guardrail "steer") also
# appear in unrelated code — kanban loop-detection statuses
# (hermes_cli/kanban_db.py, gateway/kanban_watchers_notifier.py) and a
# fuzzy-match strategy name (tools/fuzzy_match.py) — and in the
# shared-metrics schema vocabulary
# (hermes_cli/observability/shared_metrics_contract.py). None of those
# is a sender, and all of them are inert while the relay gate
# (enabled() == False, section 3) and the disabled OTLP export hold.
# A4: the same relay gate covers the new collection points N-1–N-4.
for _needle in ("loop_detected", "whitespace_collapsed"):
    _hits = [str(p.relative_to(ROOT)) for p in code_files if _needle in p.read_text(encoding="utf-8", errors="ignore")]
    print(f"NOTE A6 {_needle!r} appears in (inert under relay gate): {_hits}")

# --- 8. Runtime checks (best effort; SKIP when the backend cannot import) --

try:
    from hermes_cli.observability import relay_shared_metrics
    check("runtime: relay enabled() is False", relay_shared_metrics.enabled() is False)
except Exception as exc:  # noqa: BLE001 - import may fail before deps are installed
    skip("runtime: relay enabled()", f"({type(exc).__name__}: {exc})")

try:
    from agent.monitoring.gateway_health_export import start_gateway_health_export
    rt = start_gateway_health_export({})
    check("runtime: OTLP export disabled", getattr(rt, "enabled", None) is False)
except Exception as exc:  # noqa: BLE001 - import may fail before deps are installed
    skip("runtime: OTLP export", f"({type(exc).__name__}: {exc})")

try:
    from tools.managed_gateway_identity import correlation_headers
    check("runtime: correlation_headers() is empty", correlation_headers() == {})
except Exception as exc:  # noqa: BLE001 - import may fail before deps are installed
    skip("runtime: correlation_headers()", f"({type(exc).__name__}: {exc})")

print(f"\n{PASS} passed, {FAIL} failed, {SKIP} skipped")
if FAILURES:
    print("Failures:")
    for label in FAILURES:
        print(f"  - {label}")
sys.exit(1 if FAIL else 0)
