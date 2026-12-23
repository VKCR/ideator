import type { ReactNode } from 'react'
import { Link } from 'react-router'

/** Links to related pages, shown beside the content of a detail page. */
export function RelatedList({
  title,
  action,
  empty,
  items,
}: {
  title: string
  /** What to show next to the title, such as a button. */
  action?: ReactNode
  /** What to show when there are none. */
  empty?: string
  items: { id: number; to: string; label: string; detail?: ReactNode }[]
}) {
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">{title}</h2>
        {action}
      </div>
      {items.length === 0 && (
        <p className="text-sm text-muted-foreground">{empty}</p>
      )}
      <ul className="space-y-2 text-sm">
        {items.map(({ id, to, label, detail }) => (
          <li key={id}>
            <Link to={to} className="underline-offset-4 hover:underline">
              {label}
            </Link>
            {detail && <div className="text-muted-foreground">{detail}</div>}
          </li>
        ))}
      </ul>
    </section>
  )
}
