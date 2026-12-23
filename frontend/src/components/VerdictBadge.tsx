import type { Verdict } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { VERDICTS } from '@/lib/labels'

const COLORS: Record<Verdict, string> = {
  promising: 'bg-emerald-100 text-emerald-900',
  uncertain: 'bg-amber-100 text-amber-900',
  weak: 'bg-red-100 text-red-900',
}

export function VerdictBadge({ verdict }: { verdict: Verdict }) {
  return <Badge className={COLORS[verdict]}>{VERDICTS[verdict]}</Badge>
}
