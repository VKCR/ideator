import type { ReactNode } from 'react'

export function Section({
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
