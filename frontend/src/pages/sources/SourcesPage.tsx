import { toast } from 'sonner'
import { useSources, useSwitchSource } from '@/api/sources'
import { Page } from '@/components/Page'
import { QueryState } from '@/components/QueryState'
import { Switch } from '@/components/ui/switch'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDateTime } from '@/lib/format'
import { IngestDialog } from './IngestDialog'

export function SourcesPage() {
  const query = useSources()
  const switchSource = useSwitchSource()
  const enabled = query.data?.filter((source) => source.enabled)

  return (
    <Page
      title="Sources"
      actions={
        <IngestDialog sources={enabled?.map((source) => source.label)} />
      }
    >
      <QueryState query={query}>
        {(sources) => (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Source</TableHead>
                <TableHead className="text-right">Items</TableHead>
                <TableHead>Last change</TableHead>
                <TableHead className="text-right">On</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sources.map((source) => (
                <TableRow key={source.name}>
                  <TableCell>
                    <div className="font-medium">{source.label}</div>
                    <div className="text-muted-foreground">
                      {source.description}
                    </div>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {source.item_count.toLocaleString('en-GB')}
                  </TableCell>
                  <TableCell>
                    {source.last_change_at
                      ? formatDateTime(source.last_change_at)
                      : '–'}
                  </TableCell>
                  <TableCell className="text-right">
                    <Switch
                      aria-label={source.label}
                      checked={source.enabled}
                      disabled={switchSource.isPending}
                      onCheckedChange={(checked) =>
                        switchSource.mutate(
                          { name: source.name, enabled: checked },
                          {
                            onError: (error) =>
                              toast.error(`Could not switch ${source.label}`, {
                                description: error.message,
                              }),
                          },
                        )
                      }
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </QueryState>
    </Page>
  )
}
