/** Completes an address typed without its beginning, such as "acme.com". */
export function withScheme(url: string): string {
  const address = url.trim()
  return !address || /^[a-z]+:/i.test(address) ? address : `https://${address}`
}
