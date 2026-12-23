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
  const [previous, setPrevious] = useState(value)
  const [searched, setSearched] = useState(value)

  // The value also changes when going back or following a link. When it is the result of the last
  // search, the user may have typed more since then.
  if (value !== previous) {
    setPrevious(value)
    if (value !== searched) {
      setSearched(value)
      setText(value)
    }
  }

  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => {
      setSearched(text.trim())
      onSearch(text.trim())
    }, DELAY)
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
