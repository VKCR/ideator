import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import {
  client,
  unwrap,
  type Action,
  type LaunchRequest,
  type Run,
  type RunStatus,
  type Schemas,
} from './client'

type MineParams = Schemas['MineRequest']['params']

const ACTIVE: RunStatus[] = ['queued', 'running']
const ACTIVE_KEY = ['runs', 'active']

export function isActive(run: Run): boolean {
  return ACTIVE.includes(run.status)
}

export interface RunFilters {
  action?: Action
  status?: RunStatus
  limit: number
  offset: number
}

export function useRuns({ action, status, limit, offset }: RunFilters) {
  return useQuery({
    queryKey: ['runs', 'list', { action, status, limit, offset }],
    queryFn: () =>
      unwrap(
        client.GET('/runs', {
          params: {
            query: {
              action: action && [action],
              status: status && [status],
              limit,
              offset,
            },
          },
        }),
      ),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some(isActive) ? 2000 : false,
  })
}

export function fetchRun(id: number): Promise<Run> {
  return unwrap(
    client.GET('/runs/{run_id}', { params: { path: { run_id: id } } }),
  )
}

export function useRun(id: number) {
  return useQuery({
    queryKey: ['runs', 'detail', id],
    queryFn: () => fetchRun(id),
    refetchInterval: (query) =>
      query.state.data && isActive(query.state.data) ? 2000 : false,
  })
}

/** The runs that are queued or running, oldest first. */
export function useActiveRuns() {
  return useQuery({
    queryKey: ACTIVE_KEY,
    queryFn: async () => {
      const page = await unwrap(
        client.GET('/runs', {
          params: { query: { status: ACTIVE, limit: 200 } },
        }),
      )
      return page.items.toReversed()
    },
    // Runs can also be launched outside this window, so keep checking when there are none.
    refetchInterval: (query) => (query.state.data?.length ? 2000 : 15_000),
  })
}

/** The request that launches a skipped Mine again, this time whatever has changed. */
export function forced(run: Run): LaunchRequest | undefined {
  if (run.action !== 'mine' || run.status !== 'skipped') return undefined
  const params = run.params as MineParams
  return params.force
    ? undefined
    : { action: 'mine', params: { ...params, force: true } }
}

export function useLaunchRun() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: LaunchRequest) => unwrap(client.POST('/runs', { body })),
    onSuccess: async (run) => {
      // Show the run at once, and let its end be noticed even if it comes before the next poll.
      await queryClient.cancelQueries({ queryKey: ACTIVE_KEY })
      queryClient.setQueryData<Run[]>(ACTIVE_KEY, (runs = []) =>
        runs.some(({ id }) => id === run.id) ? runs : [...runs, run],
      )
      await queryClient.invalidateQueries({ queryKey: ['runs', 'list'] })
    },
  })
}
