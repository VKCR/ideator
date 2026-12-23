import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { client, unwrap } from './client'
import type { paths } from './schema'

export type StartupQuery = NonNullable<
  paths['/startups']['get']['parameters']['query']
>

export function useStartups(query: StartupQuery) {
  return useQuery({
    queryKey: ['startups', 'list', query],
    queryFn: () => unwrap(client.GET('/startups', { params: { query } })),
    placeholderData: keepPreviousData,
  })
}

export function useStartupFilters() {
  return useQuery({
    queryKey: ['startups', 'filters'],
    queryFn: () => unwrap(client.GET('/startups/filters')),
  })
}

export function useStartup(id: number) {
  return useQuery({
    queryKey: ['startups', 'detail', id],
    queryFn: () =>
      unwrap(
        client.GET('/startups/{startup_id}', {
          params: { path: { startup_id: id } },
        }),
      ),
  })
}
