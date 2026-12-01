/**
 * User-facing copy for a failed first-run install (bootstrap).
 *
 * The install runner reports the manifest stage name that failed (see
 * electron/bootstrap-runner.ts and the stage manifests in scripts/install.ps1 /
 * scripts/install.sh) plus the raw error text. This module turns that into an
 * Error.message the install overlay can show verbatim: a plain lead sentence
 * naming the step in everyday words and what to do next, with the raw error on
 * a trailing "Details:" line.
 *
 * Pure module: no Electron imports, unit-tested next to it.
 */

/** Manifest stage name -> everyday label. Unknown names fall back to humanizeStageName. */
export const BOOTSTRAP_STAGE_LABELS: ReadonlyMap<string, string> = new Map([
  // scripts/install.ps1 manifest
  ['uv', 'Package installer'],
  ['git', 'Git'],
  ['node', 'Node.js'],
  ['system-packages', 'System packages'],
  ['repository', 'Xinyuan source code'],
  ['python', 'Python runtime'],
  ['venv', 'Python environment'],
  ['dependencies', 'Python packages'],
  ['node-deps', 'Browser tool packages'],
  ['desktop', 'Desktop app build'],
  ['platform-sdks', 'Platform tools'],
  ['configure', 'Settings'],
  ['config-templates', 'Settings templates'],
  ['path', 'Xinyuan command'],
  ['gateway', 'Xinyuan service'],
  ['bootstrap-marker', 'Finishing touches'],
  // scripts/install.sh manifest (names that differ from the Windows one)
  ['prerequisites', 'System prerequisites'],
  ['python-deps', 'Python packages'],
  ['config', 'Settings'],
  ['setup', 'Settings'],
  ['complete', 'Finishing touches']
])

/** Same stage labels in Simplified Chinese. The install overlay shows the
 * failure copy before the backend (and its i18n) is up, so the copy follows
 * the OS locale passed in by main.ts instead of the renderer's locale. */
export const BOOTSTRAP_STAGE_LABELS_ZH: ReadonlyMap<string, string> = new Map([
  // scripts/install.ps1 manifest
  ['uv', '软件包安装器'],
  ['git', 'Git'],
  ['node', 'Node.js'],
  ['system-packages', '系统软件包'],
  ['repository', 'Xinyuan 源代码'],
  ['python', 'Python 运行时'],
  ['venv', 'Python 环境'],
  ['dependencies', 'Python 依赖包'],
  ['node-deps', '浏览器工具包'],
  ['desktop', '桌面应用构建'],
  ['platform-sdks', '平台工具'],
  ['configure', '设置'],
  ['config-templates', '设置模板'],
  ['path', 'Xinyuan 命令'],
  ['gateway', 'Xinyuan 服务'],
  ['bootstrap-marker', '收尾工作'],
  // scripts/install.sh manifest (names that differ from the Windows one)
  ['prerequisites', '系统必备组件'],
  ['python-deps', 'Python 依赖包'],
  ['config', '设置'],
  ['setup', '设置'],
  ['complete', '收尾工作']
])

function isChineseLocale(locale: string | null | undefined): boolean {
  return !!locale && locale.toLowerCase().replace('_', '-').startsWith('zh')
}

/** `system-packages` -> `System packages`. */
export function humanizeStageName(stage: string): string {
  const words = stage.replace(/[-_]+/g, ' ').trim()

  return words ? words.charAt(0).toUpperCase() + words.slice(1) : ''
}

export function bootstrapStageLabel(
  stage: string | null | undefined,
  locale?: string | null
): string | null {
  if (!stage) {
    return null
  }

  const labels = isChineseLocale(locale) ? BOOTSTRAP_STAGE_LABELS_ZH : BOOTSTRAP_STAGE_LABELS

  return labels.get(stage) ?? humanizeStageName(stage)
}

const BOOTSTRAP_FAILURE_REMEDY =
  'Common causes: no internet connection, antivirus blocking the installer, or another copy of Xinyuan running. ' +
  'Close other Xinyuan windows and choose Reload and retry; if it fails again, open the logs and send them to support.'

const BOOTSTRAP_FAILURE_REMEDY_ZH =
  '常见原因：没有网络、杀毒软件拦截了安装器，或另一个 Xinyuan 正在运行。' +
  '请关闭其他 Xinyuan 窗口后选择“重新加载并重试”；如果再次失败，请打开日志发给客服。'

/**
 * Build the Error.message for a failed bootstrap. First line is the plain
 * explanation; the raw error follows on its own "Details:" line (the raw
 * error is a diagnostic and is never translated).
 */
export function describeBootstrapFailure(
  failedStage: string | null | undefined,
  rawError: unknown,
  locale?: string | null
): string {
  const label = bootstrapStageLabel(failedStage, locale)
  const chinese = isChineseLocale(locale)

  const lead = chinese
    ? label
      ? `安装 Xinyuan 在“${label}”这一步停住了。`
      : '安装 Xinyuan 在开始前就停住了。'
    : label
      ? `Setting up Xinyuan stopped during the '${label}' step.`
      : 'Setting up Xinyuan stopped before it could finish.'

  const details = typeof rawError === 'string' && rawError.trim() ? rawError.trim() : 'unknown error'

  return `${lead} ${chinese ? BOOTSTRAP_FAILURE_REMEDY_ZH : BOOTSTRAP_FAILURE_REMEDY}\nDetails: ${details}`
}

/**
 * Error.message for an installed Hermes with a piece missing (source tree,
 * Python environment). The renderer's install overlay offers the Repair install
 * button ('hermes:bootstrap:repair'), so the copy points there. `whatIsMissing`
 * names the missing part and its path, e.g. "Python environment missing at /x".
 */
export function missingInstallPartMessage(whatIsMissing: string, locale?: string | null): string {
  if (isChineseLocale(locale)) {
    return (
      'Xinyuan 的一部分安装文件缺失了（可能被删除或被杀毒软件隔离）。' +
      '请在下方选择“修复安装”来恢复，你的对话和设置不受影响。' +
      `详情：${whatIsMissing}`
    )
  }

  return (
    "Part of Xinyuan' installation is missing (it may have been deleted or quarantined by antivirus). " +
    'Choose Repair install below to put it back — your chats and settings are not affected. ' +
    `Details: ${whatIsMissing}`
  )
}
