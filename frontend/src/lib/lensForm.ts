/** Turns the parameters that a lens declares, as a JSON Schema, into form fields and back. */

interface BaseField {
  name: string
  label: string
  description?: string
  /** Whether it only makes sense when the user has not chosen startups. */
  hiddenWithStartups?: boolean
}

export type LensField = BaseField &
  (
    | { kind: 'choice'; options: string[]; initial: string }
    | { kind: 'number'; min?: number; max?: number; initial: string }
    | { kind: 'text'; maxLength?: number; initial: string }
    | { kind: 'startups'; max?: number }
  )

/** What the user typed or chose, by field. The startups are kept apart. */
export type LensValues = Record<string, string>

interface Property {
  type?: string
  format?: string
  title?: string
  description?: string
  default?: unknown
  enum?: string[]
  minimum?: number
  maximum?: number
  maxLength?: number
  maxItems?: number
  hidden_with_startups?: boolean
  anyOf?: Property[]
}

export function readFields(schema: Record<string, unknown>): LensField[] {
  const properties = (schema.properties ?? {}) as Record<string, Property>
  return Object.entries(properties).map(([name, property]) =>
    readField(name, property),
  )
}

function readField(name: string, declared: Property): LensField {
  // An optional value is declared as either its type or null.
  const type = declared.anyOf?.find((option) => option.type !== 'null')
  const property = { ...type, ...declared }
  const base = {
    name,
    label: property.title ?? name,
    description: property.description,
    hiddenWithStartups: property.hidden_with_startups,
  }
  const initial = property.default == null ? '' : String(property.default)

  if (property.format === 'startups')
    return { ...base, kind: 'startups', max: property.maxItems }
  if (property.enum) {
    const [first = ''] = property.enum
    return {
      ...base,
      kind: 'choice',
      options: property.enum,
      initial: initial || first,
    }
  }
  if (property.type === 'integer' || property.type === 'number') {
    const { minimum: min, maximum: max } = property
    return { ...base, kind: 'number', min, max, initial }
  }
  return { ...base, kind: 'text', maxLength: property.maxLength, initial }
}

/** The fields to show, and whose values to send. */
export function visibleFields(
  fields: LensField[],
  hasStartups: boolean,
): LensField[] {
  return fields.filter((field) => !(hasStartups && field.hiddenWithStartups))
}

export function initialValues(fields: LensField[]): LensValues {
  return Object.fromEntries(
    fields.flatMap((field) =>
      field.kind === 'startups' ? [] : [[field.name, field.initial]],
    ),
  )
}

/** The parameters to send. Empty fields are left out, so that the lens uses its default. */
export function toParams(
  fields: LensField[],
  values: LensValues,
  startupIds: number[],
): Record<string, unknown> {
  const params: Record<string, unknown> = {}
  for (const field of fields) {
    if (field.kind === 'startups') {
      if (startupIds.length) params[field.name] = startupIds
      continue
    }
    const value = (values[field.name] ?? '').trim()
    if (value)
      params[field.name] = field.kind === 'number' ? Number(value) : value
  }
  return params
}
