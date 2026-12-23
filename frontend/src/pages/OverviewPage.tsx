import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useAssessments } from '@/api/assessments'
import { useIdeas } from '@/api/ideas'
import { useStartups } from '@/api/startups'
import { Page } from '@/components/Page'
import { QueryState } from '@/components/QueryState'
import { VerdictBadge } from '@/components/VerdictBadge'
import { formatDate, formatEuros } from '@/lib/format'
import { FUNDING_STAGES, MARKETS } from '@/lib/labels'

const LATEST = { limit: 6 }

export function OverviewPage() {
  const startups = useStartups(LATEST)
  const ideas = useIdeas(LATEST)
  const assessments = useAssessments(LATEST)
  const funded = useStartups({ ...LATEST, sort: 'funded' })

  return (
    <Page title="Overview">
      <div className="grid gap-x-10 gap-y-8 lg:grid-cols-2">
        <Latest
          title="Latest ideas"
          to="/ideas"
          query={ideas}
          empty={
            <>
              None yet. Launch a lens from{' '}
              <TextLink to="/startups">Startups</TextLink>.
            </>
          }
          render={(idea) => ({
            to: `/ideas/${idea.id}`,
            title: idea.title,
            text: idea.pitch,
            aside: MARKETS[idea.target_market],
          })}
        />
        <Latest
          title="Latest assessments"
          to="/assessments"
          query={assessments}
          empty={
            <>
              None yet. Launch one on an idea from{' '}
              <TextLink to="/ideas">Ideas</TextLink>.
            </>
          }
          render={(assessment) => ({
            to: `/assessments/${assessment.id}`,
            title: assessment.idea.title,
            text: assessment.rationale,
            aside: (
              <>
                <VerdictBadge verdict={assessment.verdict} />
                <div>{MARKETS[assessment.target_market]}</div>
              </>
            ),
          })}
        />
        <Latest
          title="Latest startups"
          to="/startups"
          query={startups}
          empty={
            <>
              None yet. Launch an ingestion from{' '}
              <TextLink to="/sources">Sources</TextLink>.
            </>
          }
          render={(startup) => ({
            to: `/startups/${startup.id}`,
            title: startup.name,
            text: startup.one_liner,
            aside: (
              <>
                <div>{formatDate(startup.updated_at)}</div>
                {!startup.active && <div>Closed</div>}
              </>
            ),
          })}
        />
        <Latest
          title="Recently funded"
          to="/startups?sort=funded"
          query={funded}
          keep={(startup) => startup.last_funded_at !== null}
          empty="No startup with a known funding date yet."
          render={(startup) => ({
            to: `/startups/${startup.id}`,
            title: startup.name,
            text: startup.one_liner,
            aside: (
              <>
                {startup.funding_stage !== 'unknown' && (
                  <div>{FUNDING_STAGES[startup.funding_stage]}</div>
                )}
                {startup.total_raised !== null && (
                  <div>{formatEuros(startup.total_raised)}</div>
                )}
                <div>{formatDate(startup.last_funded_at!)}</div>
                {!startup.active && <div>Closed</div>}
              </>
            ),
          })}
        />
      </div>
    </Page>
  )
}

interface Row {
  to: string
  title: string
  text: string | null
  aside: ReactNode
}

function Latest<T extends { id: number }>({
  title,
  to,
  query,
  keep = () => true,
  empty,
  render,
}: {
  title: string
  /** The page that lists them all. */
  to: string
  query: UseQueryResult<{ items: T[]; total: number }>
  keep?: (item: T) => boolean
  empty: ReactNode
  render: (item: T) => Row
}) {
  return (
    <section className="min-w-0 space-y-2">
      <div className="flex items-baseline justify-between">
        <h2 className="text-sm font-semibold">{title}</h2>
        <Link
          to={to}
          className="text-sm text-muted-foreground hover:text-foreground"
        >
          See all
        </Link>
      </div>
      <QueryState query={query}>
        {({ items }) => {
          const shown = items.filter(keep)
          if (shown.length === 0)
            return <p className="text-sm text-muted-foreground">{empty}</p>
          return (
            <ul className="divide-y border-y text-sm">
              {shown.map((item) => {
                const row = render(item)
                return (
                  <li key={item.id} className="flex gap-4 py-2">
                    <div className="min-w-0 flex-1">
                      <Link to={row.to} className="font-medium hover:underline">
                        {row.title}
                      </Link>
                      <p className="line-clamp-2 text-muted-foreground">
                        {row.text}
                      </p>
                    </div>
                    <div className="shrink-0 text-right text-muted-foreground">
                      {row.aside}
                    </div>
                  </li>
                )
              })}
            </ul>
          )
        }}
      </QueryState>
    </section>
  )
}

function TextLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="text-foreground underline underline-offset-4">
      {children}
    </Link>
  )
}
