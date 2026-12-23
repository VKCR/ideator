import type { ReactNode } from 'react'
import { useParams } from 'react-router'
import type { Run } from '@/api/client'
import { isActive, useRun } from '@/api/runs'
import { Page } from '@/components/Page'
import { ProgressBar } from '@/components/ProgressBar'
import { QueryState } from '@/components/QueryState'
import { RunStatusBadge } from '@/components/RunStatusBadge'
import { formatCost, formatDateTime, formatDuration } from '@/lib/format'
import { ACTIONS } from '@/lib/labels'

export function RunPage() {
  const id = Number(useParams().id)
  const query = useRun(id)
  const title = query.data ? `${ACTIONS[query.data.action]} #${id}` : 'Run'

  return (
    <Page title={title}>
      <QueryState query={query}>{(run) => <Details run={run} />}</QueryState>
    </Page>
  )
}

function Details({ run }: { run: Run }) {
  const params = Object.entries(run.params)
  return (
    <div className="max-w-2xl space-y-6">
      {isActive(run) && <ProgressBar value={run.progress} />}
      {run.error && (
        <p
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {run.error}
        </p>
      )}
      <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
        <Fact label="Status">
          <RunStatusBadge status={run.status} />
        </Fact>
        {run.message && <Fact label="Result">{run.message}</Fact>}
        {params.map(([name, value]) => (
          <Fact key={name} label={name}>
            {typeof value === 'string' ? value : JSON.stringify(value)}
          </Fact>
        ))}
        <Fact label="Launched">{formatDateTime(run.created_at)}</Fact>
        {run.started_at && (
          <Fact label="Started">{formatDateTime(run.started_at)}</Fact>
        )}
        {run.started_at && run.finished_at && (
          <Fact label="Duration">
            {formatDuration(run.started_at, run.finished_at)}
          </Fact>
        )}
        <Fact label="LLM cost">{formatCost(run.llm_cost)}</Fact>
      </dl>
    </div>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-words">{children}</dd>
    </>
  )
}
