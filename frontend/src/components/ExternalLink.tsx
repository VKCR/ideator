import type { ReactNode } from 'react'

/** A link to a scraped address. Anything but a web page is shown as plain text. */
export function ExternalLink({
  url,
  children,
}: {
  url: string
  children: ReactNode
}) {
  if (!/^https?:\/\//i.test(url)) return children
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="underline-offset-4 hover:underline"
    >
      {children}
    </a>
  )
}
