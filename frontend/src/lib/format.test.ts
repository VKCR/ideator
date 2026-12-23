import { expect, it } from 'vitest'
import { formatCost, formatDuration } from './format'

it.each([
  [0, '0 s'],
  [59.6, '1 min 0 s'],
  [65, '1 min 5 s'],
  [3720, '1 h 2 min'],
])('formats a duration of %d seconds', (seconds, text) => {
  const start = '2026-01-01T00:00:00Z'
  const end = new Date(Date.parse(start) + seconds * 1000).toISOString()
  expect(formatDuration(start, end)).toBe(text)
})

it.each([
  [0, '–'],
  [0.004, '< $0.01'],
  [1.234, '$1.23'],
])('formats a cost of %d dollars', (dollars, text) => {
  expect(formatCost(dollars)).toBe(text)
})
