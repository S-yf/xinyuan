import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { I18nProvider } from '@/i18n/context'
import { en } from '@/i18n/en'
import { $gateway } from '@/store/gateway'
import {
  $backendUpdateApply,
  $updateOverlayOpen,
  $updateOverlayTarget,
  resetUpdateApplyState
} from '@/store/updates'

import { UpdatesOverlay } from './updates-overlay'

const originalGateway = $gateway.get()

afterEach((): void => {
  cleanup()
  $updateOverlayOpen.set(false)
  resetUpdateApplyState()
  $gateway.set(originalGateway)
  vi.restoreAllMocks()
})

it('a failed backend update shows the updater output in the error box (no diagnostics upload)', async () => {
  $gateway.set({ request: vi.fn() } as never)
  $updateOverlayTarget.set('backend')
  $updateOverlayOpen.set(true)
  $backendUpdateApply.set({
    applying: false,
    command: null,
    error: 'apply-failed',
    log: [
      { at: 1, message: 'Pulling origin/main', stage: 'pull' },
      { at: 2, message: 'error: venv rebuild failed (exit 3)', stage: 'pull' }
    ],
    message: 'Backend update failed.',
    percent: null,
    stage: 'error'
  })

  await act(async () => {
    render(
      <I18nProvider configClient={null} initialLocale="en">
        <UpdatesOverlay />
      </I18nProvider>
    )
  })

  // The updater output is readable in the box itself.
  expect(screen.getByText(/venv rebuild failed \(exit 3\)/)).toBeTruthy()
  // Telemetry is removed: there is no send-diagnostics button anymore.
  expect(screen.queryByRole('button', { name: en.errors.sendDiagnostics })).toBeNull()
})
