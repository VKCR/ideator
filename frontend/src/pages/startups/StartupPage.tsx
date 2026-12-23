import { useParams } from 'react-router'
import type { Startup } from '@/api/client'
import { useSources } from '@/api/sources'
import { useStartup } from '@/api/startups'
import { ExternalLink } from '@/components/ExternalLink'
import { Fact, Facts } from '@/components/Facts'
import { Page } from '@/components/Page'
import { QueryState } from '@/components/QueryState'
import { RelatedList } from '@/components/RelatedList'
import { Badge } from '@/components/ui/badge'
import { formatDate, formatDateTime, formatEuros } from '@/lib/format'
import {
  FUNDING_STAGES,
  MARKETS,
  placeName,
  REVENUE_STAGES,
  VERTICALS,
} from '@/lib/labels'

export function StartupPage() {
  const query = useStartup(Number(useParams().id))
  return (
    <Page title={query.data?.name ?? 'Startup'}>
      <QueryState query={query}>
        {(startup) => <Profile startup={startup} />}
      </QueryState>
    </Page>
  )
}

function Profile({ startup }: { startup: Startup }) {
  return (
    <div className="flex gap-10">
      <div className="max-w-3xl flex-1 space-y-6">
        <div className="space-y-2">
          <p className="text-base">{startup.one_liner}</p>
          <div className="flex flex-wrap gap-1.5">
            {!startup.active && <Badge variant="outline">Closed</Badge>}
            {startup.vertical && (
              <Badge variant="secondary">{VERTICALS[startup.vertical]}</Badge>
            )}
            {startup.hq_country && (
              <Badge variant="secondary">{placeName(startup.hq_country)}</Badge>
            )}
            {startup.incubator && (
              <Badge variant="secondary">{startup.incubator}</Badge>
            )}
          </div>
        </div>
        <Facts>
          <Fact label="Problem">{startup.problem ?? '–'}</Fact>
          <Fact label="Customer">{startup.customer ?? '–'}</Fact>
          <Fact label="Business model">{startup.business_model ?? '–'}</Fact>
          <Fact label="Pricing">{startup.pricing ?? '–'}</Fact>
          <Fact label="Distribution">{startup.distribution ?? '–'}</Fact>
          <Fact label="Why now">{startup.enabler ?? '–'}</Fact>
          <Fact label="Funding">{describeFunding(startup)}</Fact>
          <Fact label="Revenue">{REVENUE_STAGES[startup.revenue_stage]}</Fact>
          <Fact label="Markets served">
            {startup.markets_served.map(placeName).join(', ') || '–'}
          </Fact>
          <Fact label="Founded">{startup.founded_year ?? '–'}</Fact>
          <Fact label="Website">
            {startup.domain ? (
              <ExternalLink url={`https://${startup.domain}`}>
                {startup.domain}
              </ExternalLink>
            ) : (
              '–'
            )}
          </Fact>
          {startup.aliases.length > 0 && (
            <Fact label="Also known as">{startup.aliases.join(', ')}</Fact>
          )}
          <Fact label="Updated">{formatDateTime(startup.updated_at)}</Fact>
        </Facts>
      </div>
      <aside className="w-72 shrink-0 space-y-6">
        <RelatedList
          title="Ideas"
          empty="None yet."
          items={startup.ideas.map((idea) => ({
            id: idea.id,
            to: `/ideas/${idea.id}`,
            label: idea.title,
            detail: MARKETS[idea.target_market],
          }))}
        />
        <Pages items={startup.items} />
      </aside>
    </div>
  )
}

function Pages({ items }: { items: Startup['items'] }) {
  const { data: sources } = useSources()
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold">Built from</h2>
      <ul className="space-y-2 text-sm">
        {items.map((item) => (
          <li key={item.id}>
            <ExternalLink url={item.url}>
              {item.source === 'manual'
                ? 'Pasted page'
                : (sources?.find((source) => source.name === item.source)
                    ?.label ?? item.source)}
            </ExternalLink>
            <div className="text-muted-foreground">
              {item.published_at
                ? `Published ${formatDate(item.published_at)}`
                : `Saved ${formatDate(item.updated_at)}`}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

function describeFunding(startup: Startup): string {
  const parts = [FUNDING_STAGES[startup.funding_stage]]
  if (startup.total_raised !== null)
    parts.push(`${formatEuros(startup.total_raised)} raised`)
  if (startup.last_funded_at)
    parts.push(`last round ${formatDate(startup.last_funded_at)}`)
  return parts.join(', ')
}
