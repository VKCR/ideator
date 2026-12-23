import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { client, unwrap } from './client'
import type { paths } from './schema'

export type AssessmentQuery = NonNullable<
  paths['/assessments']['get']['parameters']['query']
>

export function useAssessments(query: AssessmentQuery) {
  return useQuery({
    queryKey: ['assessments', 'list', query],
    queryFn: () => unwrap(client.GET('/assessments', { params: { query } })),
    placeholderData: keepPreviousData,
  })
}

export function useAssessment(id: number) {
  return useQuery({
    queryKey: ['assessments', 'detail', id],
    queryFn: () =>
      unwrap(
        client.GET('/assessments/{assessment_id}', {
          params: { path: { assessment_id: id } },
        }),
      ),
  })
}
