import createClient from 'openapi-fetch'
import type { components, paths } from './schema'

export type Schemas = components['schemas']
export type Run = Schemas['RunOut']
export type RunStatus = Schemas['RunStatus']
export type Action = Schemas['Action']
export type Source = Schemas['SourceOut']
export type Startup = Schemas['StartupDetail']
export type StartupSummary = Schemas['StartupSummary']
export type FundingStage = Schemas['FundingStage']
export type RevenueStage = Schemas['RevenueStage']
export type StartupSort = Schemas['StartupSort']
export type Vertical = Schemas['Vertical']
export type Lens = Schemas['LensOut']
export type Idea = Schemas['IdeaDetail']
export type IdeaSummary = Schemas['IdeaSummary']
export type IdeaSort = Schemas['IdeaSort']
export type Market = Schemas['Market']
export type Assessment = Schemas['AssessmentDetail']
export type AssessmentSummary = Schemas['AssessmentSummary']
export type AssessmentSort = Schemas['AssessmentSort']
export type Report = Schemas['StoredReport']
export type CitedPage = Schemas['CitedPage']
export type Verdict = Schemas['Verdict']
export type Confidence = Schemas['Confidence']
export type Competition = Schemas['Competition']
export type LaunchRequest =
  Schemas['IngestRequest'] | Schemas['MineRequest'] | Schemas['AssessRequest']

export const client = createClient<paths>({ baseUrl: '/api' })

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Returns the data of a response, or throws the reason the API gave for refusing the request. */
export async function unwrap<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await request
  if (!response.ok || data === undefined) {
    throw new ApiError(
      response.status,
      reasonOf(error) ?? describe(response.status),
    )
  }
  return data
}

function describe(status: number): string {
  // What the development server answers when nothing listens behind it.
  if (status === 502) return 'The API is not running'
  return `The API answered ${status}`
}

function reasonOf(error: unknown): string | undefined {
  if (typeof error !== 'object' || error === null || !('detail' in error))
    return undefined
  const { detail } = error
  if (typeof detail === 'string') return detail
  // Validation errors come as a list.
  if (Array.isArray(detail))
    return detail.map((item: { msg: string }) => item.msg).join('. ')
  return undefined
}
