import assert from 'node:assert/strict'

import { test } from 'vitest'

import { bootstrapStageLabel, describeBootstrapFailure, missingInstallPartMessage } from './bootstrap-failure-copy'

test('bootstrap failure copy renders in Chinese for a zh locale', () => {
  const message = describeBootstrapFailure('repository', 'read ECONNRESET', 'zh-CN')

  assert.match(message, /安装 Xinyuan 在“Xinyuan 源代码”这一步停住了/)
  assert.match(message, /常见原因：没有网络/)
  // The raw error stays untranslated on the Details line for diagnostics.
  assert.match(message, /Details: read ECONNRESET/)
  assert.equal(bootstrapStageLabel('repository', 'zh-CN'), 'Xinyuan 源代码')
})

test('bootstrap failure copy without a stage still explains itself in Chinese', () => {
  const message = describeBootstrapFailure(null, 'network down', 'zh-CN')

  assert.match(message, /安装 Xinyuan 在开始前就停住了/)
  assert.match(message, /Details: network down/)
})

test('bootstrap failure copy stays English without a zh locale', () => {
  const message = describeBootstrapFailure('repository', 'read ECONNRESET', 'en-US')

  assert.match(message, /stopped during the 'Xinyuan source code' step/)
  assert.match(message, /Common causes: no internet connection/)
  assert.equal(bootstrapStageLabel('repository'), 'Xinyuan source code')
})

test('missing install part message renders in Chinese for a zh locale', () => {
  assert.match(
    missingInstallPartMessage('Python environment missing at /x', 'zh-CN'),
    /一部分安装文件缺失了.*请在下方选择“修复安装”来恢复/
  )
})
