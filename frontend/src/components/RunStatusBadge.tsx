import type { ComponentProps } from 'react'
import type { RunStatus } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { RUN_STATUSES } from '@/lib/labels'

const VARIANTS: Record<RunStatus, ComponentProps<typeof Badge>['variant']> = {
  queued: 'outline',
  running: 'default',
  succeeded: 'secondary',
  failed: 'destructive',
  skipped: 'outline',
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  return <Badge variant={VARIANTS[status]}>{RUN_STATUSES[status]}</Badge>
}
