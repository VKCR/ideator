import type { Action, RunStatus } from '@/api/client'

export const ACTIONS: Record<Action, string> = {
  ingest: 'Ingest',
  mine: 'Mine',
  assess: 'Assess',
}

export const RUN_STATUSES: Record<RunStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Succeeded',
  failed: 'Failed',
  skipped: 'Skipped',
}

export function keysOf<T extends string>(labels: Record<T, string>): T[] {
  return Object.keys(labels) as T[]
}
