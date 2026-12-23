import { Link, useSearchParams } from 'react-router'
import { Button } from '@/components/ui/button'
import { PAGE_SIZE, readPage, withPage } from '@/lib/urlState'

/** The number of results, and links to the other pages of the list. */
export function Pagination({ total, noun }: { total: number; noun: string }) {
  const [params] = useSearchParams()
  const page = readPage(params)
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  const link = (label: string, target: number) =>
    target >= 1 && target <= pages ? (
      <Button variant="outline" size="sm" asChild>
        <Link to={{ search: withPage(params, target).toString() }}>
          {label}
        </Link>
      </Button>
    ) : (
      <Button variant="outline" size="sm" disabled>
        {label}
      </Button>
    )

  return (
    <nav
      aria-label="Pages"
      className="flex items-center justify-between text-sm text-muted-foreground"
    >
      <span>
        {total.toLocaleString('en-GB')} {noun}
        {total === 1 ? '' : 's'}
      </span>
      {(pages > 1 || page > 1) && (
        <span className="flex items-center gap-2">
          {link('Previous', Math.min(page - 1, pages))}
          Page {page} of {pages}
          {link('Next', page + 1)}
        </span>
      )}
    </nav>
  )
}
