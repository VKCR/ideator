import { useState } from 'react'
import type { Lens } from '@/api/client'
import { useLenses } from '@/api/lenses'
import { useLaunchRun } from '@/api/runs'
import { LabelledSelect } from '@/components/LabelledSelect'
import { QueryState } from '@/components/QueryState'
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
import { MARKETS } from '@/lib/labels'
import {
  initialValues,
  readFields,
  toParams,
  visibleFields,
  type LensField,
} from '@/lib/lensForm'

export interface ChosenStartup {
  id: number
  name: string
}

export function MineDialog({
  startups,
  onLaunched,
}: {
  startups: ChosenStartup[]
  onLaunched: () => void
}) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState<string>()
  const query = useLenses()

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          Mine{startups.length > 0 && ` ${startups.length} selected`}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Look for ideas</DialogTitle>
          <DialogDescription>
            A lens draws ideas from the startups. Models are paid for with your
            OpenRouter credits.
          </DialogDescription>
        </DialogHeader>
        <QueryState query={query}>
          {(lenses) => {
            const lens = lenses.find((one) => one.name === name) ?? lenses[0]
            if (!lens) return <p>There is no lens.</p>
            return (
              <>
                <LabelledSelect
                  label="Lens"
                  description={lens.description}
                  options={Object.fromEntries(
                    lenses.map((one) => [one.name, one.label]),
                  )}
                  value={lens.name}
                  onChange={setName}
                />
                <LensForm
                  key={lens.name}
                  lens={lens}
                  startups={startups}
                  onLaunched={() => {
                    setOpen(false)
                    onLaunched()
                  }}
                />
              </>
            )
          }}
        </QueryState>
      </DialogContent>
    </Dialog>
  )
}

function LensForm({
  lens,
  startups,
  onLaunched,
}: {
  lens: Lens
  startups: ChosenStartup[]
  onLaunched: () => void
}) {
  const fields = visibleFields(readFields(lens.parameters), startups.length > 0)
  const [values, setValues] = useState(() => initialValues(fields))
  const [force, setForce] = useState(false)
  const launch = useLaunchRun()
  const hasTooMany = fields.some(
    (field) =>
      field.kind === 'startups' && startups.length > (field.max ?? Infinity),
  )

  return (
    <form
      className="contents"
      onSubmit={(event) => {
        event.preventDefault()
        const params = toParams(
          fields,
          values,
          startups.map(({ id }) => id),
        )
        launch.mutate(
          { action: 'mine', params: { lens: lens.name, params, force } },
          { onSuccess: onLaunched },
        )
      }}
    >
      {fields.map((field) =>
        field.kind === 'startups' ? (
          <ChosenStartups key={field.name} field={field} startups={startups} />
        ) : (
          <Field
            key={field.name}
            field={field}
            value={values[field.name] ?? ''}
            onChange={(value) => setValues({ ...values, [field.name]: value })}
          />
        ),
      )}
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-0.5 size-4 accent-primary"
          checked={force}
          onChange={(event) => setForce(event.target.checked)}
        />
        <span>
          Force
          <span className="block text-muted-foreground">
            Look for new ideas even if the startups have not changed.
          </span>
        </span>
      </label>
      {launch.isError && (
        <p role="alert" className="text-sm text-destructive">
          {launch.error.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={launch.isPending || hasTooMany}>
          Launch
        </Button>
      </DialogFooter>
    </form>
  )
}

function Field({
  field,
  value,
  onChange,
}: {
  field: Exclude<LensField, { kind: 'startups' }>
  value: string
  onChange: (value: string) => void
}) {
  if (field.kind === 'choice') {
    const labels: Record<string, string> = MARKETS
    return (
      <LabelledSelect
        label={field.label}
        description={field.description}
        options={Object.fromEntries(
          field.options.map((option) => [option, labels[option] ?? option]),
        )}
        value={value}
        onChange={onChange}
      />
    )
  }
  return (
    <label className="flex flex-col gap-1.5 text-sm">
      <span className="font-medium">{field.label}</span>
      <Input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        {...(field.kind === 'number'
          ? { type: 'number', min: field.min, max: field.max }
          : { maxLength: field.maxLength })}
      />
      {field.description && (
        <span className="text-muted-foreground">{field.description}</span>
      )}
    </label>
  )
}

function ChosenStartups({
  field,
  startups,
}: {
  field: Extract<LensField, { kind: 'startups' }>
  startups: ChosenStartup[]
}) {
  return (
    <div className="space-y-1.5 text-sm">
      <div className="font-medium">{field.label}</div>
      <p className="text-muted-foreground">
        {startups.length
          ? startups.map(({ name }) => name).join(', ')
          : `${field.description ?? ''} Select some in the list to choose them yourself.`}
      </p>
      {field.max !== undefined && startups.length > field.max && (
        <p role="alert" className="text-destructive">
          This lens takes {field.max} startups at most, and {startups.length}{' '}
          are selected.
        </p>
      )}
    </div>
  )
}
