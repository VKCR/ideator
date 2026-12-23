import { Link, useParams } from 'react-router'
import type { Idea } from '@/api/client'
import { useIdea } from '@/api/ideas'
import { useLenses } from '@/api/lenses'
import { Fact, Facts } from '@/components/Facts'
import { Page } from '@/components/Page'
import { QueryState } from '@/components/QueryState'
import { RelatedList } from '@/components/RelatedList'
import { VerdictBadge } from '@/components/VerdictBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { formatDate, formatDateTime } from '@/lib/format'
import { CONFIDENCES, MARKETS } from '@/lib/labels'
import { AssessDialog } from '@/pages/ideas/AssessDialog'

export function IdeaPage() {
  const query = useIdea(Number(useParams().id))
  return (
    <Page
      title={query.data?.title ?? 'Idea'}
      actions={
        query.data && (
          <AssessDialog idea={query.data}>
            <Button>Assess</Button>
          </AssessDialog>
        )
      }
    >
      <QueryState query={query}>{(idea) => <Details idea={idea} />}</QueryState>
    </Page>
  )
}

function Details({ idea }: { idea: Idea }) {
  const { data: lenses } = useLenses()
  return (
    <div className="flex gap-10">
      <div className="max-w-3xl flex-1 space-y-6">
        <div className="space-y-2">
          <p className="text-base">{idea.pitch}</p>
          <div className="flex flex-wrap gap-1.5">
            <Badge variant="secondary">{MARKETS[idea.target_market]}</Badge>
            <Badge variant="secondary">
              {lenses?.find((lens) => lens.name === idea.lens)?.label ??
                idea.lens}
            </Badge>
          </div>
        </div>
        <Facts>
          <Fact label="What changed">{idea.what_changed}</Fact>
          <Fact label="Problem">{idea.problem}</Fact>
          <Fact label="Customer">{idea.customer}</Fact>
          <Fact label="Business model">{idea.business_model}</Fact>
          <Fact label="Distribution">{idea.distribution}</Fact>
          <Fact label="Why now">{idea.enabler}</Fact>
          <Fact label="Created">
            {formatDateTime(idea.created_at)}, by{' '}
            <Link to={`/runs/${idea.run_id}`} className="hover:underline">
              run #{idea.run_id}
            </Link>
          </Fact>
        </Facts>
      </div>
      <aside className="w-72 shrink-0 space-y-6">
        <RelatedList
          title="Assessments"
          empty="Not assessed yet."
          items={idea.assessments.map((assessment) => ({
            id: assessment.id,
            to: `/assessments/${assessment.id}`,
            label: `${MARKETS[assessment.target_market]}, ${formatDate(assessment.created_at)}`,
            detail: (
              <>
                <VerdictBadge verdict={assessment.verdict} />{' '}
                {CONFIDENCES[assessment.confidence]} confidence
              </>
            ),
          }))}
        />
        <div className="space-y-3">
          <RelatedList
            title="Inspired by"
            items={idea.inspirations.map((startup) => ({
              id: startup.id,
              to: `/startups/${startup.id}`,
              label: startup.name,
              detail: startup.one_liner,
            }))}
          />
          <Button asChild variant="outline" size="sm">
            <Link
              to="/startups"
              state={{
                selected: idea.inspirations.map(({ id, name }) => ({
                  id,
                  name,
                })),
              }}
            >
              Select all
            </Link>
          </Button>
        </div>
      </aside>
    </div>
  )
}
