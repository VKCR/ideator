import { useEffect, useState } from 'react'
import { Input } from '@/components/ui/input'

const DELAY = 300

/** A search field that waits for a pause in typing before searching. */
export function SearchInput({
  label,
  value,
  onSearch,
}: {
  label: string
  value: string
  onSearch: (value: string) => void
}) {
  const [text, setText] = useState(value)
  const [searched, setSearched] = useState(value)

  // The value also changes when going back or following a link.
  if (value !== searched) {
    setSearched(value)
    if (value !== text.trim()) setText(value)
  }

  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => onSearch(text.trim()), DELAY)
    return () => clearTimeout(timer)
  }, [text, value, onSearch])

  return (
    <Input
      type="search"
      aria-label={label}
      placeholder={label}
      className="w-64"
      maxLength={200}
      value={text}
      onChange={(event) => setText(event.target.value)}
    />
  )
}
