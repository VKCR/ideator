import { Link } from 'react-router'
import type { Market, Run } from '@/api/client'
import { useIdea } from '@/api/ideas'
import { useLenses } from '@/api/lenses'
import { useStartup } from '@/api/startups'
import { ExternalLink } from '@/components/ExternalLink'
import { Fact } from '@/components/Facts'
import { MARKETS } from '@/lib/labels'
import { readFields } from '@/lib/lensForm'

/** What the user chose when launching the run. */
export function RunParams({ run }: { run: Run }) {
  if (run.action === 'ingest') return <IngestParams params={run.params} />
  if (run.action === 'mine') return <MineParams params={run.params} />
  return <AssessParams params={run.params} />
}

function IngestParams({ params }: { params: { url?: string } }) {
  if (!params.url) return null
  return (
    <Fact label="Page">
      <ExternalLink url={params.url}>{params.url}</ExternalLink>
    </Fact>
  )
}

function MineParams({
  params,
}: {
  params: { lens?: string; params?: Record<string, unknown>; force?: boolean }
}) {
  const { data: lenses } = useLenses()
  const lens = lenses?.find(({ name }) => name === params.lens)
  const labels: Record<string, string> = MARKETS
  const fields = lens ? readFields(lens.parameters) : []
  return (
    <>
      <Fact label="Lens">{lens?.label ?? params.lens}</Fact>
      {fields.map((field) => {
        const value = params.params?.[field.name]
        if (Array.isArray(value))
          return (
            value.length > 0 && (
              <Fact key={field.name} label={field.label}>
                <ul>
                  {(value as number[]).map((id) => (
                    <li key={id}>
                      <StartupLink id={id} />
                    </li>
                  ))}
                </ul>
              </Fact>
            )
          )
        if (value === undefined || value === '') return null
        return (
          <Fact key={field.name} label={field.label}>
            {(field.kind === 'choice' && labels[String(value)]) ||
              String(value)}
          </Fact>
        )
      })}
      {params.force && <Fact label="Forced">Yes</Fact>}
    </>
  )
}

function AssessParams({
  params,
}: {
  params: { idea?: number; target_market?: Market }
}) {
  const { data: idea } = useIdea(params.idea!)
  return (
    <>
      <Fact label="Idea">
        <Link
          to={`/ideas/${params.idea}`}
          className="underline underline-offset-4"
        >
          {idea?.title ?? `#${params.idea}`}
        </Link>
      </Fact>
      <Fact label="Target market">{MARKETS[params.target_market!]}</Fact>
    </>
  )
}

function StartupLink({ id }: { id: number }) {
  const { data: startup } = useStartup(id)
  return (
    <Link
      to={`/startups/${id}`}
      className="underline underline-offset-4 hover:text-foreground"
    >
      {startup?.name ?? `#${id}`}
    </Link>
  )
}
