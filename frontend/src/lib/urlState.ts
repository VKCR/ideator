export const PAGE_SIZE = 50

/** Reads a filter from the URL, ignoring a value that is not one of the options. */
export function readOption<T extends string>(
  params: URLSearchParams,
  key: string,
  options: readonly T[],
): T | undefined {
  const value = params.get(key)
  return options.find((option) => option === value)
}

/** Reads a positive whole number from the URL. */
export function readNumber(
  params: URLSearchParams,
  key: string,
): number | undefined {
  const value = Number(params.get(key))
  return Number.isSafeInteger(value) && value > 0 ? value : undefined
}

/** Reads the page number from the URL, starting at 1. */
export function readPage(params: URLSearchParams): number {
  return readNumber(params, 'page') ?? 1
}

/** Changes filters in the URL. An empty value removes its filter, and the list goes back to its first page. */
export function withFilters(
  params: URLSearchParams,
  changes: Record<string, string | undefined>,
): URLSearchParams {
  const next = new URLSearchParams(params)
  next.delete('page')
  for (const [key, value] of Object.entries(changes)) {
    if (value) next.set(key, value)
    else next.delete(key)
  }
  return next
}

export function withPage(
  params: URLSearchParams,
  page: number,
): URLSearchParams {
  const next = new URLSearchParams(params)
  if (page > 1) next.set('page', String(page))
  else next.delete('page')
  return next
}
