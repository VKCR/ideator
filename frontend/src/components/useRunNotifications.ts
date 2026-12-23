import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { toast } from 'sonner'
import type { LaunchRequest, Run } from '@/api/client'
import { fetchRun, forced, isActive, useLaunchRun } from '@/api/runs'
import { ACTIONS } from '@/lib/labels'

type Launch = (
  body: LaunchRequest,
  options: { onError: (error: Error) => void },
) => void

/** When a run ends, says how it went and refreshes the data shown. */
export function useRunNotifications(activeRuns: Run[] | undefined) {
  const queryClient = useQueryClient()
  const { mutate: launch } = useLaunchRun()
  const previous = useRef<number[]>([])

  useEffect(() => {
    if (!activeRuns) return
    const ids = activeRuns.map((run) => run.id)
    const ended = previous.current.filter((id) => !ids.includes(id))
    previous.current = ids

    for (const id of ended) {
      void fetchRun(id).then((run) => {
        if (isActive(run)) return
        notify(run, launch)
        return queryClient.invalidateQueries()
      }, console.error)
    }
  }, [activeRuns, launch, queryClient])
}

function notify(run: Run, launch: Launch) {
  const action = ACTIONS[run.action]
  if (run.status === 'failed') {
    toast.error(`${action} failed`, {
      description: run.error,
      duration: Infinity,
    })
  } else if (run.status === 'skipped') {
    const again = forced(run)
    toast.info(`${action} skipped`, {
      description: run.message,
      ...(again && {
        duration: 20_000,
        action: {
          label: 'Run anyway',
          onClick: () =>
            launch(again, { onError: (error) => toast.error(error.message) }),
        },
      }),
    })
  } else {
    toast.success(`${action} finished`, { description: run.message })
  }
}
