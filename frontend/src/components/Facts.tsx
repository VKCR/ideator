import type { ReactNode } from 'react'

/** A list of labelled values. */
export function Facts({ children }: { children: ReactNode }) {
  return (
    <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-sm">{children}</dl>
  )
}

export function Fact({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-words">{children}</dd>
    </>
  )
}
