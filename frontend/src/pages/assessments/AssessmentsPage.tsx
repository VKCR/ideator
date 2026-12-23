import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import type { AssessmentSummary } from '@/api/client'
import { useAssessments } from '@/api/assessments'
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
import { formatDateTime } from '@/lib/format'
import {
  ASSESSMENT_SORTS,
  COMPETITIONS,
  CONFIDENCES,
  keysOf,
  MARKETS,
  VERDICTS,
} from '@/lib/labels'
import {
  PAGE_SIZE,
  readNumber,
  readOption,
  readPage,
  withFilters,
} from '@/lib/urlState'

export function AssessmentsPage() {
  const [params, setParams] = useSearchParams()
  const filters = {
    q: params.get('q') ?? undefined,
    target_market: readOption(params, 'target_market', keysOf(MARKETS)),
    verdict: readOption(params, 'verdict', keysOf(VERDICTS)),
    confidence: readOption(params, 'confidence', keysOf(CONFIDENCES)),
    competition: readOption(params, 'competition', keysOf(COMPETITIONS)),
    run_id: readNumber(params, 'run'),
    sort: readOption(params, 'sort', keysOf(ASSESSMENT_SORTS)),
  }
  const isFiltered = Object.entries(filters).some(
    ([key, value]) => key !== 'sort' && value,
  )
  const query = useAssessments({
    ...filters,
    limit: PAGE_SIZE,
    offset: (readPage(params) - 1) * PAGE_SIZE,
  })

  const filterBy = (key: string) => (value: string | undefined) =>
    setParams((current) => withFilters(current, { [key]: value }))
  const search = useCallback(
    // Each search replaces the previous one, so that going back leaves the list.
    (q: string) =>
      setParams((current) => withFilters(current, { q }), { replace: true }),
    [setParams],
  )

  return (
    <Page title="Assessments">
      <div className="flex flex-wrap gap-2">
        <SearchInput
          label="Search assessments"
          value={filters.q ?? ''}
          onSearch={search}
        />
        <FilterSelect
          label="Verdict"
          options={VERDICTS}
          value={filters.verdict}
          onChange={filterBy('verdict')}
        />
        <FilterSelect
          label="Confidence"
          options={CONFIDENCES}
          value={filters.confidence}
          onChange={filterBy('confidence')}
        />
        <FilterSelect
          label="Competition"
          options={COMPETITIONS}
          value={filters.competition}
          onChange={filterBy('competition')}
        />
        <FilterSelect
          label="Market"
          options={MARKETS}
          value={filters.target_market}
          onChange={filterBy('target_market')}
        />
        <FilterSelect
          label="Sort"
          allLabel={`Sort: ${ASSESSMENT_SORTS.newest.toLowerCase()}`}
          options={{ verdict: ASSESSMENT_SORTS.verdict }}
          value={filters.sort === 'newest' ? undefined : filters.sort}
          onChange={filterBy('sort')}
        />
        {filters.run_id && (
          <Button
            variant="secondary"
            onClick={() => filterBy('run')(undefined)}
          >
            From run #{filters.run_id} ×
          </Button>
        )}
      </div>
      <QueryState query={query}>
        {({ items, total }) =>
          total === 0 ? (
            <p className="text-sm text-muted-foreground">
              {isFiltered ? (
                'No assessment matches these filters.'
              ) : (
                <>
                  No assessment yet. Launch one on an idea from{' '}
                  <Link
                    to="/ideas"
                    className="text-foreground underline underline-offset-4"
                  >
                    Ideas
                  </Link>
                  .
                </>
              )}
            </p>
          ) : (
            <>
              <Results assessments={items} />
              <Pagination total={total} noun="assessment" />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}

function Results({ assessments }: { assessments: AssessmentSummary[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Assessment</TableHead>
          <TableHead>Verdict</TableHead>
          <TableHead>Confidence</TableHead>
          <TableHead>Competition</TableHead>
          <TableHead>Market</TableHead>
          <TableHead>Date</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {assessments.map((assessment) => (
          <TableRow key={assessment.id}>
            <TableCell className="max-w-2xl whitespace-normal">
              <Link
                to={`/assessments/${assessment.id}`}
                className="font-medium hover:underline"
              >
                {assessment.idea.title}
              </Link>
              <div className="line-clamp-2 text-muted-foreground">
                {assessment.rationale}
              </div>
            </TableCell>
            <TableCell>
              <VerdictBadge verdict={assessment.verdict} />
            </TableCell>
            <TableCell>{CONFIDENCES[assessment.confidence]}</TableCell>
            <TableCell>{COMPETITIONS[assessment.competition]}</TableCell>
            <TableCell>{MARKETS[assessment.target_market]}</TableCell>
            <TableCell>{formatDateTime(assessment.created_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
