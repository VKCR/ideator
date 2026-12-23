import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { keysOf } from '@/lib/labels'

// The select component does not accept an empty value.
const ALL = 'all'

export function FilterSelect<T extends string>({
  label,
  allLabel = `${label}: all`,
  options,
  value,
  onChange,
}: {
  label: string
  /** What to show when nothing is chosen. */
  allLabel?: string
  options: Record<T, string>
  value: T | undefined
  onChange: (value: T | undefined) => void
}) {
  return (
    <Select
      value={value ?? ALL}
      onValueChange={(next) => onChange(next === ALL ? undefined : (next as T))}
    >
      <SelectTrigger aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={ALL}>{allLabel}</SelectItem>
        {keysOf(options).map((key) => (
          <SelectItem key={key} value={key}>
            {options[key]}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
