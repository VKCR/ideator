import { Link, useNavigate, useParams } from 'react-router'
import type { Run } from '@/api/client'
import { forced, isActive, useLaunchRun, useRun } from '@/api/runs'
import { Fact, Facts } from '@/components/Facts'
import { Page } from '@/components/Page'
import { ProgressBar } from '@/components/ProgressBar'
import { QueryState } from '@/components/QueryState'
import { RunStatusBadge } from '@/components/RunStatusBadge'
import { Button } from '@/components/ui/button'
import { formatCost, formatDateTime, formatDuration } from '@/lib/format'
import { ACTIONS } from '@/lib/labels'
import { RunParams } from '@/pages/runs/RunParams'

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
  const isDone = run.status === 'succeeded' || run.status === 'skipped'
  return (
    <div className="max-w-2xl space-y-6">
      {isActive(run) && <ProgressBar value={run.progress} />}
      {run.status === 'queued' && (
        <p className="text-sm text-muted-foreground">
          Runs are executed one at a time, by the worker. If nothing happens,
          check that it is running, on the same database as the API.
        </p>
      )}
      {run.error && (
        <p
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {run.error}
        </p>
      )}
      <Facts>
        <Fact label="Status">
          <RunStatusBadge status={run.status} />
        </Fact>
        {run.message && (
          <Fact label={isDone ? 'Result' : 'Last step'}>{run.message}</Fact>
        )}
        <RunParams run={run} />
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
      </Facts>
      <NextStep run={run} />
    </div>
  )
}

/** Where to go once the run has ended. */
function NextStep({ run }: { run: Run }) {
  const launch = useLaunchRun()
  const navigate = useNavigate()
  const again = forced(run)
  if (again)
    return (
      <div className="space-y-2">
        <Button
          disabled={launch.isPending}
          onClick={() =>
            launch.mutate(again, {
              onSuccess: ({ id }) => navigate(`/runs/${id}`),
            })
          }
        >
          Run anyway
        </Button>
        {launch.isError && (
          <p role="alert" className="text-sm text-destructive">
            {launch.error.message}
          </p>
        )}
      </div>
    )
  // A run that failed may have saved some ideas first.
  if (run.action === 'mine' && ['succeeded', 'failed'].includes(run.status))
    return (
      <Button asChild variant="outline">
        <Link to={`/ideas?run=${run.id}`}>See the ideas</Link>
      </Button>
    )
  if (run.action === 'assess' && run.status === 'succeeded')
    return (
      <Button asChild variant="outline">
        <Link to={`/assessments?run=${run.id}`}>See the assessment</Link>
      </Button>
    )
  return null
}
