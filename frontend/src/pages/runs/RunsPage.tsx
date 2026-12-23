import { Link, useSearchParams } from 'react-router'
import { useRuns } from '@/api/runs'
import { FilterSelect } from '@/components/FilterSelect'
import { Page } from '@/components/Page'
import { Pagination } from '@/components/Pagination'
import { QueryState } from '@/components/QueryState'
import { RunStatusBadge } from '@/components/RunStatusBadge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatCost, formatDateTime, formatDuration } from '@/lib/format'
import { ACTIONS, keysOf, RUN_STATUSES } from '@/lib/labels'
import { PAGE_SIZE, readOption, readPage, withFilters } from '@/lib/urlState'

export function RunsPage() {
  const [params, setParams] = useSearchParams()
  const action = readOption(params, 'action', keysOf(ACTIONS))
  const status = readOption(params, 'status', keysOf(RUN_STATUSES))
  const offset = (readPage(params) - 1) * PAGE_SIZE
  const query = useRuns({ action, status, limit: PAGE_SIZE, offset })

  return (
    <Page title="Runs">
      <div className="flex gap-2">
        <FilterSelect
          label="Action"
          options={ACTIONS}
          value={action}
          onChange={(value) =>
            setParams(withFilters(params, { action: value }))
          }
        />
        <FilterSelect
          label="Status"
          options={RUN_STATUSES}
          value={status}
          onChange={(value) =>
            setParams(withFilters(params, { status: value }))
          }
        />
      </div>
      <QueryState query={query}>
        {({ items, total }) =>
          total === 0 ? (
            <p className="text-sm text-muted-foreground">
              {action || status
                ? 'No run matches these filters.'
                : 'No run yet.'}
            </p>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Run</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Result</TableHead>
                    <TableHead>Launched</TableHead>
                    <TableHead className="text-right">Duration</TableHead>
                    <TableHead className="text-right">Cost</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((run) => (
                    <TableRow key={run.id}>
                      <TableCell>
                        <Link
                          to={`/runs/${run.id}`}
                          className="font-medium hover:underline"
                        >
                          {ACTIONS[run.action]} #{run.id}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <RunStatusBadge status={run.status} />
                      </TableCell>
                      <TableCell className="max-w-md truncate text-muted-foreground">
                        {run.error ?? run.message}
                      </TableCell>
                      <TableCell>{formatDateTime(run.created_at)}</TableCell>
                      <TableCell className="text-right tabular-nums">
                        {run.started_at && run.finished_at
                          ? formatDuration(run.started_at, run.finished_at)
                          : '–'}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {formatCost(run.llm_cost)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <Pagination total={total} noun="run" />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}
