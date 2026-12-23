import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import type { IdeaSummary } from '@/api/client'
import { useIdeas } from '@/api/ideas'
import { useLenses } from '@/api/lenses'
import { FilterSelect } from '@/components/FilterSelect'
import { Page } from '@/components/Page'
import { Pagination } from '@/components/Pagination'
import { QueryState } from '@/components/QueryState'
import { SearchInput } from '@/components/SearchInput'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDate } from '@/lib/format'
import { IDEA_SORTS, keysOf, MARKETS } from '@/lib/labels'
import {
  PAGE_SIZE,
  readNumber,
  readOption,
  readPage,
  withFilters,
} from '@/lib/urlState'

export function IdeasPage() {
  const [params, setParams] = useSearchParams()
  const filters = {
    q: params.get('q') ?? undefined,
    lens: params.get('lens') ?? undefined,
    target_market: readOption(params, 'target_market', keysOf(MARKETS)),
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
          label="Sort"
          allLabel={`Sort: ${IDEA_SORTS.newest.toLowerCase()}`}
          options={{ title: IDEA_SORTS.title }}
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
          <TableHead>Created</TableHead>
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
              {idea.inspirations.map((startup, index) => (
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
            </TableCell>
            <TableCell>{formatDate(idea.created_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
