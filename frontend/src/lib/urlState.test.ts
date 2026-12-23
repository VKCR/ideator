import { describe, expect, it } from 'vitest'
import { readOption, readPage, withFilters, withPage } from './urlState'

const url = (query: string) => new URLSearchParams(query)

describe('readOption', () => {
  it('returns a known value and ignores the others', () => {
    expect(
      readOption(url('status=failed'), 'status', ['failed', 'queued']),
    ).toBe('failed')
    expect(
      readOption(url('status=hacked'), 'status', ['failed']),
    ).toBeUndefined()
    expect(readOption(url(''), 'status', ['failed'])).toBeUndefined()
  })
})

describe('readPage', () => {
  it.each([
    ['page=3', 3],
    ['', 1],
    ['page=0', 1],
    ['page=-2', 1],
    ['page=1.5', 1],
    ['page=abc', 1],
  ])('reads %s', (query, page) => {
    expect(readPage(url(query))).toBe(page)
  })
})

describe('withFilters', () => {
  it('keeps the other filters and goes back to the first page', () => {
    const next = withFilters(url('action=ingest&status=failed&page=4'), {
      status: 'queued',
    })
    expect(next.toString()).toBe('action=ingest&status=queued')
  })

  it('removes empty filters', () => {
    expect(
      withFilters(url('status=failed'), { status: undefined }).toString(),
    ).toBe('')
  })

  it('does not change the current URL', () => {
    const current = url('status=failed')
    withFilters(current, { status: 'queued' })
    expect(current.toString()).toBe('status=failed')
  })
})

describe('withPage', () => {
  it('leaves the first page out of the URL', () => {
    expect(withPage(url('status=failed'), 2).toString()).toBe(
      'status=failed&page=2',
    )
    expect(withPage(url('status=failed&page=2'), 1).toString()).toBe(
      'status=failed',
    )
  })
})
