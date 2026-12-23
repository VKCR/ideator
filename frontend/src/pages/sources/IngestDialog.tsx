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
import { Input } from '@/components/ui/input'
import { withScheme } from '@/lib/address'

export function IngestDialog({
  sources,
}: {
  /** The sources switched on, once known. */
  sources: string[] | undefined
}) {
  const [open, setOpen] = useState(false)
  const [url, setUrl] = useState('')
  const launch = useLaunchRun()
  const address = withScheme(url)

  const onOpenChange = (next: boolean) => {
    launch.reset()
    setUrl('')
    setOpen(next)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button disabled={!sources}>Ingest</Button>
      </DialogTrigger>
      <DialogContent>
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault()
            launch.mutate(
              { action: 'ingest', params: address ? { url: address } : {} },
              { onSuccess: () => onOpenChange(false) },
            )
          }}
        >
          <DialogHeader>
            <DialogTitle>Launch an ingestion</DialogTitle>
            <DialogDescription>
              {describe(address, sources ?? [])} Models are paid for with your
              OpenRouter credits.
            </DialogDescription>
          </DialogHeader>
          <label className="flex flex-col gap-1.5 text-sm">
            <span className="font-medium">Page about a startup (optional)</span>
            <Input
              inputMode="url"
              placeholder="https://"
              maxLength={2000}
              value={url}
              onChange={(event) => setUrl(event.target.value)}
            />
          </label>
          {launch.isError && (
            <p role="alert" className="text-sm text-destructive">
              {launch.error.message}
            </p>
          )}
          <DialogFooter>
            <Button
              type="submit"
              disabled={launch.isPending || (!address && !sources?.length)}
            >
              Launch
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function describe(address: string, sources: string[]): string {
  if (address) return 'Adds the startup that this page is about.'
  if (!sources.length)
    return 'Every source is switched off, so give the address of a page.'
  return `Scrapes ${sources.join(', ')} then writes the profile of each startup with new or changed information.`
}
