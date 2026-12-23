import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { client, unwrap, type Source } from './client'

const KEY = ['sources']

export function useSources() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => unwrap(client.GET('/sources')),
  })
}

export function useSwitchSource() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ name, enabled }: { name: string; enabled: boolean }) =>
      unwrap(
        client.PATCH('/sources/{name}', {
          params: { path: { name } },
          body: { enabled },
        }),
      ),
    onSuccess: (updated) =>
      queryClient.setQueryData<Source[]>(KEY, (sources) =>
        sources?.map((source) =>
          source.name === updated.name ? updated : source,
        ),
      ),
  })
}
