import { expect, it } from 'vitest'
import type { Run } from './client'
import { forced } from './runs'

const run = {
  action: 'mine',
  status: 'skipped',
  params: { lens: 'fake', params: { size: 1 }, force: false },
} as unknown as Run

it('launches a skipped lens again with the same parameters', () => {
  expect(forced(run)).toEqual({
    action: 'mine',
    params: { lens: 'fake', params: { size: 1 }, force: true },
  })
})

it('only forces a lens that was skipped', () => {
  expect(forced({ ...run, status: 'succeeded' })).toBeUndefined()
  expect(forced({ ...run, action: 'ingest' })).toBeUndefined()
  expect(
    forced({ ...run, params: { ...run.params, force: true } }),
  ).toBeUndefined()
})
