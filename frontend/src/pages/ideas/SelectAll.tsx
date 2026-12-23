import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

/** Opens the Startups page with the startups that inspired an idea selected. */
export function SelectAll({
  startups,
}: {
  startups: { id: number; name: string }[]
}) {
  return (
    <Button asChild variant="outline" size="sm">
      <Link
        to="/startups"
        state={{ selected: startups.map(({ id, name }) => ({ id, name })) }}
      >
        Select all
      </Link>
    </Button>
  )
}
