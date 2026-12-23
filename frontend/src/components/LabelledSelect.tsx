import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { keysOf } from '@/lib/labels'

/** A choice in a form. */
export function LabelledSelect<T extends string>({
  label,
  description,
  options,
  value,
  onChange,
}: {
  label: string
  description?: string
  options: Record<T, string>
  value: T
  onChange: (value: T) => void
}) {
  return (
    <div className="space-y-1.5 text-sm">
      <div className="font-medium">{label}</div>
      <Select value={value} onValueChange={(next) => onChange(next as T)}>
        <SelectTrigger aria-label={label} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {keysOf(options).map((key) => (
            <SelectItem key={key} value={key}>
              {options[key]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {description && <p className="text-muted-foreground">{description}</p>}
    </div>
  )
}
