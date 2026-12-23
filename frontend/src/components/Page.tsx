import type { ReactNode } from 'react'

/** The frame of every page: a title and its buttons at the top, then the content. */
export function Page({
  title,
  actions,
  children,
}: {
  title: ReactNode
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <>
      <header className="flex h-14 items-center justify-between gap-4 border-b px-6">
        <h1 className="truncate text-lg font-semibold">{title}</h1>
        <div className="flex shrink-0 gap-2">{actions}</div>
      </header>
      <div className="space-y-4 p-6">{children}</div>
    </>
  )
}
