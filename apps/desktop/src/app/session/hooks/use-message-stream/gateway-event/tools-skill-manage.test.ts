// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'

import { handleToolEvent } from './tools'
import type { GatewayEventContext } from './types'

function skillManageComplete(fromActiveSource: boolean, replayed = false): GatewayEventContext {
  const payload = { args: { action: 'create', name: 'weekly-summary' }, name: 'skill_manage', result: { success: true } }

  return {
    deps: {},
    event: { payload, replayed, session_id: '', type: 'tool.complete' },
    explicitSid: '',
    fromActiveSource: () => fromActiveSource,
    isActiveEvent: false,
    occurredAt: 0,
    payload,
    scheduleConfigRefresh: vi.fn(),
    sessionId: null
  } as unknown as GatewayEventContext
}

describe('a finished skill_manage call', () => {
  // The first-skill IA counter (ia.sticking.*) was removed with the
  // telemetry shutdown; the event is still handled, it just records nothing.
  it('is handled without recording anything', () => {
    expect(handleToolEvent(skillManageComplete(false))).toBe(true)
    expect(handleToolEvent(skillManageComplete(true, true))).toBe(true)
    expect(handleToolEvent(skillManageComplete(true))).toBe(true)
  })
})
