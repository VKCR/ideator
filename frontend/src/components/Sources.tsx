import type { CitedPage } from '@/api/client'
import { ExternalLink } from '@/components/ExternalLink'
import { Section } from '@/components/Section'

/** The web pages that something relies on. */
export function Sources({ pages }: { pages: CitedPage[] }) {
  return (
    <Section title="Sources">
      <ul className="space-y-1.5 text-sm">
        {pages.map((page) => (
          <li key={page.number} className="flex gap-2">
            <span className="w-8 shrink-0 text-right text-muted-foreground tabular-nums">
              {page.number}
            </span>
            <span className="min-w-0 wrap-anywhere">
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
