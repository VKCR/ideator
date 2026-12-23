import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import type { Assessment, CitedPage, Report } from '@/api/client'
import { useAssessment } from '@/api/assessments'
import { ExternalLink } from '@/components/ExternalLink'
import { Fact, Facts } from '@/components/Facts'
import { Page } from '@/components/Page'
import { QueryState } from '@/components/QueryState'
import { VerdictBadge } from '@/components/VerdictBadge'
import { Badge } from '@/components/ui/badge'
import { formatDateTime } from '@/lib/format'
import { COMPETITIONS, CONFIDENCES, MARKETS } from '@/lib/labels'

export function AssessmentPage() {
  const query = useAssessment(Number(useParams().id))
  return (
    <Page
      title={query.data ? `Assessment: ${query.data.idea.title}` : 'Assessment'}
    >
      <QueryState query={query}>
        {(assessment) => <Details assessment={assessment} />}
      </QueryState>
    </Page>
  )
}

function Details({ assessment }: { assessment: Assessment }) {
  const { report } = assessment
  const { competition, market } = report
  const pages = new Map(report.sources.map((page) => [page.number, page]))
  return (
    <div className="flex gap-10">
      <article className="max-w-3xl flex-1 space-y-8 text-sm">
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <VerdictBadge verdict={assessment.verdict} />
            <Badge variant="secondary">
              {CONFIDENCES[assessment.confidence]} confidence
            </Badge>
            <Badge variant="secondary">
              {MARKETS[assessment.target_market]}
            </Badge>
          </div>
          <p className="text-base">{report.rationale}</p>
        </div>

        <Section
          title="Local competition"
          badge={COMPETITIONS[competition.rating]}
        >
          <p>{competition.summary}</p>
          <ul className="space-y-3">
            {competition.companies.map((company, index) => (
              <li key={index}>
                <span className="font-medium">{company.name}</span>
                {company.stage && (
                  <span className="text-muted-foreground">
                    {' '}
                    · {company.stage}
                  </span>
                )}
                <div>
                  {company.description}
                  <Citations numbers={company.pages} pages={pages} />
                </div>
              </li>
            ))}
          </ul>
        </Section>
        <Section title="Transfer blockers">
          <Statements items={report.blockers} pages={pages} />
        </Section>
        <Section title="Local enablers">
          <Statements items={report.enablers} pages={pages} />
        </Section>
        <Section title="Market size" badge={market.estimate}>
          <Statements items={market.reasoning} pages={pages} />
        </Section>
        <Section title="Key risks">
          <Statements items={report.risks} pages={pages} />
        </Section>
        <Sources pages={report.sources} />
      </article>
      <aside className="w-72 shrink-0">
        <Facts>
          <Fact label="Idea">
            <Link
              to={`/ideas/${assessment.idea.id}`}
              className="underline-offset-4 hover:underline"
            >
              {assessment.idea.title}
            </Link>
          </Fact>
          <Fact label="Date">{formatDateTime(assessment.created_at)}</Fact>
          <Fact label="Run">
            <Link
              to={`/runs/${assessment.run_id}`}
              className="underline-offset-4 hover:underline"
            >
              #{assessment.run_id}
            </Link>
          </Fact>
        </Facts>
      </aside>
    </div>
  )
}

function Section({
  title,
  badge,
  children,
}: {
  title: string
  badge?: string
  children: ReactNode
}) {
  return (
    <section className="space-y-3">
      <h2 className="flex items-baseline gap-2 text-base font-semibold">
        {title}
        {badge && (
          <span className="text-sm font-normal text-muted-foreground">
            {badge}
          </span>
        )}
      </h2>
      {children}
    </section>
  )
}

function Statements({
  items,
  pages,
}: {
  items: { text: string; pages: number[] }[]
  pages: Map<number, CitedPage>
}) {
  if (items.length === 0)
    return <p className="text-muted-foreground">Nothing found.</p>
  return (
    <ul className="list-disc space-y-2 pl-4">
      {items.map((item, index) => (
        <li key={index}>
          {item.text}
          <Citations numbers={item.pages} pages={pages} />
        </li>
      ))}
    </ul>
  )
}

/** Links to the pages that support a statement. */
function Citations({
  numbers,
  pages,
}: {
  numbers: number[]
  pages: Map<number, CitedPage>
}) {
  if (numbers.length === 0)
    return <span className="text-muted-foreground"> (no source)</span>
  return (
    <span className="text-muted-foreground">
      {numbers.map((number) => {
        const page = pages.get(number)
        return (
          <span key={number} title={page?.title}>
            {' '}
            [
            {page ? (
              <ExternalLink url={page.url}>{number}</ExternalLink>
            ) : (
              number
            )}
            ]
          </span>
        )
      })}
    </span>
  )
}

function Sources({ pages }: { pages: Report['sources'] }) {
  return (
    <Section title="Sources">
      <ul className="space-y-1.5">
        {pages.map((page) => (
          <li key={page.number} className="flex gap-2">
            <span className="w-8 shrink-0 text-right text-muted-foreground tabular-nums">
              {page.number}
            </span>
            <span className="min-w-0">
              <ExternalLink url={page.url}>{page.title}</ExternalLink>
              <span className="block truncate text-muted-foreground">
                {page.url}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Section>
  )
}
