const dateTime = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDateTime(value: string): string {
  return dateTime.format(new Date(value))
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
