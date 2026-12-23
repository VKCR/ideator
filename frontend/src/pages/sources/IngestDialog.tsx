import { useState } from 'react'
import { useLaunchRun } from '@/api/runs'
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

export function IngestDialog({ sources }: { sources: string[] }) {
  const [open, setOpen] = useState(false)
  const launch = useLaunchRun()

  const onOpenChange = (next: boolean) => {
    launch.reset()
    setOpen(next)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button disabled={sources.length === 0}>Ingest</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Launch an ingestion</DialogTitle>
          <DialogDescription>
            Scrapes {sources.join(', ')} then writes the profile of each startup
            with new or changed information. Models are paid for with your
            OpenRouter credits.
          </DialogDescription>
        </DialogHeader>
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
                { action: 'ingest', params: {} },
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
