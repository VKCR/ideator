import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { toast } from 'sonner'
import type { Run } from '@/api/client'
import { fetchRun, isActive } from '@/api/runs'
import { ACTIONS } from '@/lib/labels'

/** When a run ends, says how it went and refreshes the data shown. */
export function useRunNotifications(activeRuns: Run[] | undefined) {
  const queryClient = useQueryClient()
  const previous = useRef<number[]>([])

  useEffect(() => {
    if (!activeRuns) return
    const ids = activeRuns.map((run) => run.id)
    const ended = previous.current.filter((id) => !ids.includes(id))
    previous.current = ids

    for (const id of ended) {
      void fetchRun(id).then((run) => {
        if (isActive(run)) return
        notify(run)
        return queryClient.invalidateQueries()
      }, console.error)
    }
  }, [activeRuns, queryClient])
}

function notify(run: Run) {
  const action = ACTIONS[run.action]
  if (run.status === 'failed') {
    toast.error(`${action} failed`, {
      description: run.error,
      duration: Infinity,
    })
  } else if (run.status === 'skipped') {
    toast.info(`${action} skipped`, { description: run.message })
  } else {
    toast.success(`${action} finished`, { description: run.message })
  }
}
