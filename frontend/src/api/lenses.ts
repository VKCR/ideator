import { useQuery } from '@tanstack/react-query'
import { client, unwrap } from './client'

export function useLenses() {
  return useQuery({
    queryKey: ['lenses'],
    queryFn: () => unwrap(client.GET('/lenses')),
  })
}
