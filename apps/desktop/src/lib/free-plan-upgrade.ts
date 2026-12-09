import { buildManageSubscriptionUrl } from '@/app/settings/billing/use-billing-state'
import type { ErrorSurface } from '@/lib/error-surface'

export function freePlanPlansUrl({ billingUrl, orgId }: ErrorSurface): string {
  return billingUrl ?? buildManageSubscriptionUrl({ org_id: orgId ?? null, portal_url: null })
}
