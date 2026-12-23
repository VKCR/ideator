import { QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { queryClient } from '@/api/queryClient'
import { Layout } from '@/components/Layout'
import { Page } from '@/components/Page'
import { AssessmentPage } from '@/pages/assessments/AssessmentPage'
import { AssessmentsPage } from '@/pages/assessments/AssessmentsPage'
import { IdeaPage } from '@/pages/ideas/IdeaPage'
import { IdeasPage } from '@/pages/ideas/IdeasPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { RunPage } from '@/pages/runs/RunPage'
import { RunsPage } from '@/pages/runs/RunsPage'
import { SourcesPage } from '@/pages/sources/SourcesPage'
import { StartupPage } from '@/pages/startups/StartupPage'
import { StartupsPage } from '@/pages/startups/StartupsPage'

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <OverviewPage /> },
      { path: '/sources', element: <SourcesPage /> },
      { path: '/startups', element: <StartupsPage /> },
      { path: '/startups/:id', element: <StartupPage /> },
      { path: '/ideas', element: <IdeasPage /> },
      { path: '/ideas/:id', element: <IdeaPage /> },
      { path: '/assessments', element: <AssessmentsPage /> },
      { path: '/assessments/:id', element: <AssessmentPage /> },
      { path: '/runs', element: <RunsPage /> },
      { path: '/runs/:id', element: <RunPage /> },
      {
        path: '*',
        element: <Page title="Page not found">There is nothing here.</Page>,
      },
    ],
  },
])

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
