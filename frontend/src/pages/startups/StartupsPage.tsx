import { useCallback, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router'
import type { StartupSummary } from '@/api/client'
import { useStartupFilters, useStartups } from '@/api/startups'
import { FilterSelect } from '@/components/FilterSelect'
import { Page } from '@/components/Page'
import { Pagination } from '@/components/Pagination'
import { QueryState } from '@/components/QueryState'
import { SearchInput } from '@/components/SearchInput'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDate, formatEuros } from '@/lib/format'
import {
  FUNDING_STAGES,
  keysOf,
  placeName,
  REVENUE_STAGES,
  STARTUP_SORTS,
  VERTICALS,
} from '@/lib/labels'
import { PAGE_SIZE, readOption, readPage, withFilters } from '@/lib/urlState'
import { MineDialog, type ChosenStartup } from '@/pages/startups/MineDialog'

export function StartupsPage() {
  const [params, setParams] = useSearchParams()
  const filters = {
    q: params.get('q') ?? undefined,
    vertical: readOption(params, 'vertical', keysOf(VERTICALS)),
    country: params.get('country') ?? undefined,
    incubator: params.get('incubator') ?? undefined,
    funding_stage: readOption(params, 'funding_stage', keysOf(FUNDING_STAGES)),
    revenue_stage: readOption(params, 'revenue_stage', keysOf(REVENUE_STAGES)),
    sort: readOption(params, 'sort', keysOf(STARTUP_SORTS)),
  }
  const isFiltered = Object.entries(filters).some(
    ([key, value]) => key !== 'sort' && value,
  )
  const query = useStartups({
    ...filters,
    limit: PAGE_SIZE,
    offset: (readPage(params) - 1) * PAGE_SIZE,
  })
  const { data: options } = useStartupFilters()
  // Kept while browsing, so that startups can be selected from several searches.
  // An idea's page can link here with its startups selected.
  const linked = useLocation().state as { selected: ChosenStartup[] } | null
  const [selected, setSelected] = useState(linked?.selected ?? [])
  const toggle = ({ id, name }: ChosenStartup) =>
    setSelected((current) =>
      current.some((startup) => startup.id === id)
        ? current.filter((startup) => startup.id !== id)
        : [...current, { id, name }],
    )

  const filterBy = (key: string) => (value: string | undefined) =>
    setParams((current) => withFilters(current, { [key]: value }))
  const search = useCallback(
    // Each search replaces the previous one, so that going back leaves the list.
    (q: string) =>
      setParams((current) => withFilters(current, { q }), { replace: true }),
    [setParams],
  )

  return (
    <Page
      title="Startups"
      actions={
        <>
          {selected.length > 0 && (
            <Button variant="ghost" onClick={() => setSelected([])}>
              Clear selection
            </Button>
          )}
          <MineDialog startups={selected} onLaunched={() => setSelected([])} />
        </>
      }
    >
      <div className="flex flex-wrap gap-2">
        <SearchInput
          label="Search startups"
          value={filters.q ?? ''}
          onSearch={search}
        />
        <FilterSelect
          label="Vertical"
          options={VERTICALS}
          value={filters.vertical}
          onChange={filterBy('vertical')}
        />
        <FilterSelect
          label="Country"
          options={Object.fromEntries(
            (options?.countries ?? []).map((code) => [code, placeName(code)]),
          )}
          value={filters.country}
          onChange={filterBy('country')}
        />
        <FilterSelect
          label="Incubator"
          options={Object.fromEntries(
            (options?.incubators ?? []).map((name) => [name, name]),
          )}
          value={filters.incubator}
          onChange={filterBy('incubator')}
        />
        <FilterSelect
          label="Funding"
          options={FUNDING_STAGES}
          value={filters.funding_stage}
          onChange={filterBy('funding_stage')}
        />
        <FilterSelect
          label="Revenue"
          options={REVENUE_STAGES}
          value={filters.revenue_stage}
          onChange={filterBy('revenue_stage')}
        />
        <FilterSelect
          label="Sort"
          allLabel={`Sort: ${STARTUP_SORTS.updated.toLowerCase()}`}
          options={{
            name: STARTUP_SORTS.name,
            funded: STARTUP_SORTS.funded,
            raised: STARTUP_SORTS.raised,
          }}
          value={filters.sort === 'updated' ? undefined : filters.sort}
          onChange={filterBy('sort')}
        />
      </div>
      <QueryState query={query}>
        {({ items, total }) =>
          total === 0 ? (
            <p className="text-sm text-muted-foreground">
              {isFiltered ? (
                'No startup matches these filters.'
              ) : (
                <>
                  No startup yet. Launch an ingestion from{' '}
                  <Link
                    to="/sources"
                    className="text-foreground underline underline-offset-4"
                  >
                    Sources
                  </Link>
                  .
                </>
              )}
            </p>
          ) : (
            <>
              <Results startups={items} selected={selected} onToggle={toggle} />
              <Pagination total={total} noun="startup" />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}

function Results({
  startups,
  selected,
  onToggle,
}: {
  startups: StartupSummary[]
  selected: ChosenStartup[]
  onToggle: (startup: ChosenStartup) => void
}) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-8" />
          <TableHead>Startup</TableHead>
          <TableHead>Vertical</TableHead>
          <TableHead>Country</TableHead>
          <TableHead>Incubator</TableHead>
          <TableHead>Funding</TableHead>
          <TableHead>Revenue</TableHead>
          <TableHead>Updated</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {startups.map((startup) => (
          <TableRow key={startup.id}>
            <TableCell>
              <input
                type="checkbox"
                aria-label={`Select ${startup.name}`}
                className="block size-4 accent-primary"
                checked={selected.some(({ id }) => id === startup.id)}
                onChange={() => onToggle(startup)}
              />
            </TableCell>
            <TableCell className="max-w-md whitespace-normal">
              <Link
                to={`/startups/${startup.id}`}
                className="font-medium hover:underline"
              >
                {startup.name}
              </Link>
              {!startup.active && (
                <Badge variant="outline" className="ml-2">
                  Closed
                </Badge>
              )}
              <div className="text-muted-foreground">{startup.one_liner}</div>
            </TableCell>
            <TableCell>
              {startup.vertical ? VERTICALS[startup.vertical] : '–'}
            </TableCell>
            <TableCell>
              {startup.hq_country ? placeName(startup.hq_country) : '–'}
            </TableCell>
            <TableCell>{startup.incubator ?? '–'}</TableCell>
            <TableCell>
              {startup.funding_stage === 'unknown'
                ? '–'
                : FUNDING_STAGES[startup.funding_stage]}
              {startup.total_raised !== null && (
                <div className="text-muted-foreground">
                  {formatEuros(startup.total_raised)}
                </div>
              )}
            </TableCell>
            <TableCell>
              {startup.revenue_stage === 'unknown'
                ? '–'
                : REVENUE_STAGES[startup.revenue_stage]}
            </TableCell>
            <TableCell>{formatDate(startup.updated_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
