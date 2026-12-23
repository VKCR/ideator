import {
  Building2,
  ClipboardCheck,
  Database,
  LayoutDashboard,
  Lightbulb,
  ListChecks,
  type LucideIcon,
} from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router'
import { useActiveRuns } from '@/api/runs'
import { ProgressBar } from '@/components/ProgressBar'
import { Toaster } from '@/components/ui/sonner'
import { useRunNotifications } from '@/components/useRunNotifications'
import { ACTIONS } from '@/lib/labels'
import { cn } from '@/lib/utils'

const SECTIONS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/sources', label: 'Sources', icon: Database },
  { to: '/startups', label: 'Startups', icon: Building2 },
  { to: '/ideas', label: 'Ideas', icon: Lightbulb },
  { to: '/assessments', label: 'Assessments', icon: ClipboardCheck },
  { to: '/runs', label: 'Runs', icon: ListChecks },
]

export function Layout() {
  return (
    <div className="flex h-screen">
      <aside className="flex w-52 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground">
        <Link to="/" className="flex h-14 items-center px-5 font-semibold">
          Ideator
        </Link>
        <nav aria-label="Sections" className="flex-1 space-y-0.5 px-2">
          {SECTIONS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-2 rounded-md px-3 py-1.5 text-sm hover:bg-sidebar-accent',
                  isActive && 'bg-sidebar-accent font-medium',
                )
              }
            >
              <Icon className="size-4 text-muted-foreground" />
              {label}
            </NavLink>
          ))}
        </nav>
        <CurrentRun />
      </aside>
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
      <Toaster theme="light" closeButton />
    </div>
  )
}

function CurrentRun() {
  const { data: runs } = useActiveRuns()
  useRunNotifications(runs)
  // Runs are executed oldest first, so the first one is running or about to.
  const current = runs?.[0]
  if (!current) return null
  const waiting = runs.length - 1

  return (
    <Link
      to={`/runs/${current.id}`}
      className="space-y-2 border-t px-5 py-3 text-sm hover:bg-sidebar-accent"
    >
      <div className="flex justify-between">
        <span className="font-medium">{ACTIONS[current.action]}</span>
        <span className="text-muted-foreground">
          {current.status === 'queued'
            ? 'Queued'
            : `${Math.round(current.progress * 100)}%`}
        </span>
      </div>
      <ProgressBar value={current.progress} />
      {waiting > 0 && (
        <p className="text-xs text-muted-foreground">{waiting} more queued</p>
      )}
    </Link>
  )
}
