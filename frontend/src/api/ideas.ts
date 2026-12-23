import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { client, unwrap } from './client'
import type { paths } from './schema'

export type IdeaQuery = NonNullable<
  paths['/ideas']['get']['parameters']['query']
>

export function useIdeas(query: IdeaQuery) {
  return useQuery({
    queryKey: ['ideas', 'list', query],
    queryFn: () => unwrap(client.GET('/ideas', { params: { query } })),
    placeholderData: keepPreviousData,
  })
}

export function useIdea(id: number) {
  return useQuery({
    queryKey: ['ideas', 'detail', id],
    queryFn: () =>
      unwrap(
        client.GET('/ideas/{idea_id}', { params: { path: { idea_id: id } } }),
      ),
  })
}
