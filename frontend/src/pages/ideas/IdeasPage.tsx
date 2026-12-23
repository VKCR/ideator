import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import type { IdeaSummary } from '@/api/client'
import { useIdeas } from '@/api/ideas'
import { useLenses } from '@/api/lenses'
import { useRuns } from '@/api/runs'
import { FilterSelect } from '@/components/FilterSelect'
import { Page } from '@/components/Page'
import { Pagination } from '@/components/Pagination'
import { QueryState } from '@/components/QueryState'
import { SearchInput } from '@/components/SearchInput'
import { VerdictBadge } from '@/components/VerdictBadge'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDate, formatDateTime } from '@/lib/format'
import { IDEA_SORTS, keysOf, MARKETS, VERDICTS } from '@/lib/labels'
import {
  PAGE_SIZE,
  readNumber,
  readOption,
  readPage,
  withFilters,
} from '@/lib/urlState'
import { AssessDialog } from '@/pages/ideas/AssessDialog'
import { SelectAll } from '@/pages/ideas/SelectAll'

const ASSESSED = { ...VERDICTS, not_assessed: 'Not assessed' }

export function IdeasPage() {
  const [params, setParams] = useSearchParams()
  const filters = {
    q: params.get('q') ?? undefined,
    lens: params.get('lens') ?? undefined,
    target_market: readOption(params, 'target_market', keysOf(MARKETS)),
    verdict: readOption(params, 'verdict', keysOf(ASSESSED)),
    run_id: readNumber(params, 'run'),
    sort: readOption(params, 'sort', keysOf(IDEA_SORTS)),
  }
  const isFiltered = Object.entries(filters).some(
    ([key, value]) => key !== 'sort' && value,
  )
  const query = useIdeas({
    ...filters,
    limit: PAGE_SIZE,
    offset: (readPage(params) - 1) * PAGE_SIZE,
  })
  const { data: lenses } = useLenses()
  const { data: runs } = useRuns({ action: 'mine', limit: 200, offset: 0 })
  // The # keeps the newest first: an object lists keys that are plain numbers in ascending order.
  const runOptions: Record<string, string> = Object.fromEntries(
    (runs?.items ?? [])
      .filter(({ status }) => status === 'succeeded' || status === 'failed')
      .map((run) => {
        const lens = lenses?.find(({ name }) => name === run.params.lens)
        return [
          `#${run.id}`,
          `#${run.id} ${lens?.label ?? String(run.params.lens)}, ${formatDateTime(run.created_at)}`,
        ]
      }),
  )
  const chosenRun = filters.run_id && `#${filters.run_id}`
  // A run's page can link here for a run that is not in the list.
  if (chosenRun) runOptions[chosenRun] ??= `Run ${chosenRun}`

  const filterBy = (key: string) => (value: string | undefined) =>
    setParams((current) => withFilters(current, { [key]: value }))
  const search = useCallback(
    // Each search replaces the previous one, so that going back leaves the list.
    (q: string) =>
      setParams((current) => withFilters(current, { q }), { replace: true }),
    [setParams],
  )

  return (
    <Page title="Ideas">
      <div className="flex flex-wrap gap-2">
        <SearchInput
          label="Search ideas"
          value={filters.q ?? ''}
          onSearch={search}
        />
        <FilterSelect
          label="Lens"
          options={Object.fromEntries(
            (lenses ?? []).map(({ name, label }) => [name, label]),
          )}
          value={filters.lens}
          onChange={filterBy('lens')}
        />
        <FilterSelect
          label="Market"
          options={MARKETS}
          value={filters.target_market}
          onChange={filterBy('target_market')}
        />
        <FilterSelect
          label="Verdict"
          options={ASSESSED}
          value={filters.verdict}
          onChange={filterBy('verdict')}
        />
        <FilterSelect
          label="Run"
          options={runOptions}
          value={chosenRun || undefined}
          onChange={(value) => filterBy('run')(value?.slice(1))}
        />
        <FilterSelect
          label="Sort"
          allLabel={`Sort: ${IDEA_SORTS.newest.toLowerCase()}`}
          options={{ title: IDEA_SORTS.title }}
          value={filters.sort === 'newest' ? undefined : filters.sort}
          onChange={filterBy('sort')}
        />
      </div>
      <QueryState query={query}>
        {({ items, total }) =>
          total === 0 ? (
            <p className="text-sm text-muted-foreground">
              {isFiltered ? (
                'No idea matches these filters.'
              ) : (
                <>
                  No idea yet. Launch a lens from{' '}
                  <Link
                    to="/startups"
                    className="text-foreground underline underline-offset-4"
                  >
                    Startups
                  </Link>
                  .
                </>
              )}
            </p>
          ) : (
            <>
              <Results ideas={items} />
              <Pagination total={total} noun="idea" />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}

function Results({ ideas }: { ideas: IdeaSummary[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Idea</TableHead>
          <TableHead>Market</TableHead>
          <TableHead>Inspired by</TableHead>
          <TableHead>Verdict</TableHead>
          <TableHead>Created</TableHead>
          <TableHead />
        </TableRow>
      </TableHeader>
      <TableBody>
        {ideas.map((idea) => (
          <TableRow key={idea.id}>
            <TableCell className="max-w-2xl whitespace-normal">
              <Link
                to={`/ideas/${idea.id}`}
                className="font-medium hover:underline"
              >
                {idea.title}
              </Link>
              <div className="line-clamp-2 text-muted-foreground">
                {idea.pitch}
              </div>
            </TableCell>
            <TableCell>{MARKETS[idea.target_market]}</TableCell>
            <TableCell className="max-w-48 whitespace-normal">
              {idea.inspirations.slice(0, 3).map((startup, index) => (
                <span key={startup.id}>
                  {index > 0 && ', '}
                  <Link
                    to={`/startups/${startup.id}`}
                    className="hover:underline"
                  >
                    {startup.name}
                  </Link>
                </span>
              ))}
              {idea.inspirations.length > 3 &&
                ` and ${idea.inspirations.length - 3} more`}
              <div className="mt-1.5">
                <SelectAll startups={idea.inspirations} />
              </div>
            </TableCell>
            <TableCell>
              {idea.latest_assessment ? (
                <Link to={`/assessments/${idea.latest_assessment.id}`}>
                  <VerdictBadge verdict={idea.latest_assessment.verdict} />
                  {idea.latest_assessment.target_market !==
                    idea.target_market && (
                    <div className="text-muted-foreground">
                      for {MARKETS[idea.latest_assessment.target_market]}
                    </div>
                  )}
                </Link>
              ) : (
                '–'
              )}
            </TableCell>
            <TableCell>{formatDate(idea.created_at)}</TableCell>
            <TableCell>
              <AssessDialog idea={idea}>
                <Button variant="outline" size="sm">
                  Assess
                </Button>
              </AssessDialog>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
