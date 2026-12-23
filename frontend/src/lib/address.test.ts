import { expect, it } from 'vitest'
import { withScheme } from './address'

it.each([
  [' acme.com/about ', 'https://acme.com/about'],
  ['acme.com:8080', 'https://acme.com:8080'],
  ['http://acme.com', 'http://acme.com'],
  ['HTTPS://acme.com', 'HTTPS://acme.com'],
  ['  ', ''],
])('completes the address %j', (typed, address) => {
  expect(withScheme(typed)).toBe(address)
})
