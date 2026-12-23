import { useState, type ReactNode } from 'react'
import type { Market } from '@/api/client'
import { useLaunchRun } from '@/api/runs'
import { LabelledSelect } from '@/components/LabelledSelect'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { MARKETS } from '@/lib/labels'

export function AssessDialog({
  idea,
  children,
}: {
  idea: { id: number; title: string; target_market: Market }
  /** The button that opens the dialog. */
  children: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [market, setMarket] = useState(idea.target_market)
  const launch = useLaunchRun()

  const onOpenChange = (next: boolean) => {
    launch.reset()
    setMarket(idea.target_market)
    setOpen(next)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>{children}</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Assess this idea</DialogTitle>
          <DialogDescription>
            Researches “{idea.title}” on the web, then writes a report. Models
            and searches are paid for with your OpenRouter credits.
          </DialogDescription>
        </DialogHeader>
        <LabelledSelect
          label="Target market"
          options={MARKETS}
          value={market}
          onChange={setMarket}
        />
        {launch.isError && (
          <p role="alert" className="text-sm text-destructive">
            {launch.error.message}
          </p>
        )}
        <DialogFooter>
          <Button
            disabled={launch.isPending}
            onClick={() =>
              launch.mutate(
                {
                  action: 'assess',
                  params: { idea: idea.id, target_market: market },
                },
                { onSuccess: () => onOpenChange(false) },
              )
            }
          >
            Launch
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
