import type { GatewayAutostartCopy } from './types_gateway_autostart'

export const zhGatewayAutostart: GatewayAutostartCopy = {
  sectionTitle: '启动',
  title: '登录时在后台运行 Xinyuan',
  tooltip:
    '无需打开应用，定时任务和手机连接也能正常工作。如果关闭此项，登录后请打开 Xinyuan 再使用这些功能。',
  changeLater: '随时可以在“设置 → 网关”中更改。',
  infoLabel: '关于在后台运行 Xinyuan',
  status: {
    updating: '正在更新…',
    activeLaunchd: '已启用 · macOS LaunchAgent',
    activeSystemd: '已启用 · systemd 用户服务',
    activeWindows: '已启用 · Windows 登录启动',
    activeGeneric: '已启用 · 已安装登录服务'
  },
  applyFailed: '无法开启后台运行。稍后可在设置中更改。',
  loadFailed: '无法读取后台设置',
  saveFailed: '无法更改后台设置',
  unavailable: {
    managed: '系统配置已接管此项，Xinyuan 无法在此处更改。',
    aliasUnavailable:
      '请先在 Windows 设置 > 应用 > 高级应用设置 > 应用执行别名中开启 Xinyuan 应用执行别名，然后重试。',
    container: 'Xinyuan 在容器中运行时不可用。',
    unsupported: '这台电脑无法在登录时于后台运行 Xinyuan。'
  }
}
