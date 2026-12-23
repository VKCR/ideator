const dateTime = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDateTime(value: string): string {
  return dateTime.format(new Date(value))
}

const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' })

export function formatDate(value: string): string {
  // Without a time, JavaScript assumes UTC, which can be the day before in local time.
  const isDay = value.length === 'YYYY-MM-DD'.length
  return date.format(new Date(isDay ? `${value}T00:00` : value))
}

const euros = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'EUR',
  notation: 'compact',
  maximumSignificantDigits: 3,
})

export function formatEuros(amount: number): string {
  return euros.format(amount)
}

/** The time between two dates, such as "1 min 5 s". */
export function formatDuration(start: string, end: string): string {
  const seconds = Math.max(
    0,
    Math.round((Date.parse(end) - Date.parse(start)) / 1000),
  )
  const [hours, minutes] = [
    Math.floor(seconds / 3600),
    Math.floor(seconds / 60) % 60,
  ]
  if (hours) return `${hours} h ${minutes} min`
  return minutes ? `${minutes} min ${seconds % 60} s` : `${seconds} s`
}

export function formatCost(dollars: number): string {
  if (dollars === 0) return '–'
  return dollars < 0.01 ? '< $0.01' : `$${dollars.toFixed(2)}`
}
