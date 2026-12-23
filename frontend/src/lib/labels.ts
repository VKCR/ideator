import type {
  Action,
  AssessmentSort,
  Competition,
  Confidence,
  FundingStage,
  IdeaSort,
  Market,
  RevenueStage,
  RunStatus,
  StartupSort,
  Verdict,
  Vertical,
} from '@/api/client'

export const ACTIONS: Record<Action, string> = {
  ingest: 'Ingest',
  mine: 'Mine',
  assess: 'Assess',
}

export const RUN_STATUSES: Record<RunStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Succeeded',
  failed: 'Failed',
  skipped: 'Skipped',
}

export const FUNDING_STAGES: Record<FundingStage, string> = {
  unknown: 'Unknown',
  bootstrapped: 'Bootstrapped',
  pre_seed: 'Pre-seed',
  seed: 'Seed',
  series_a: 'Series A',
  series_b_or_later: 'Series B or later',
}

export const REVENUE_STAGES: Record<RevenueStage, string> = {
  unknown: 'Unknown',
  pre_revenue: 'Pre-revenue',
  post_revenue: 'Post-revenue',
  profitable: 'Profitable',
}

export const STARTUP_SORTS: Record<StartupSort, string> = {
  updated: 'Last updated',
  name: 'Name',
  funded: 'Last funded',
  raised: 'Most raised',
}

export const IDEA_SORTS: Record<IdeaSort, string> = {
  newest: 'Newest',
  title: 'Title',
}

export const MARKETS: Record<Market, string> = {
  france: 'France',
  eu: 'European Union',
  world: 'World',
}

/** The choices that lenses offer in their parameters. */
export const LENS_CHOICES: Record<string, string> = {
  ...MARKETS,
  unbundle: 'Unbundle',
  rebundle: 'Rebundle',
}

export const ASSESSMENT_SORTS: Record<AssessmentSort, string> = {
  newest: 'Newest',
  verdict: 'Best verdict',
}

export const VERDICTS: Record<Verdict, string> = {
  promising: 'Promising',
  uncertain: 'Uncertain',
  weak: 'Weak',
}

export const CONFIDENCES: Record<Confidence, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
}

export const COMPETITIONS: Record<Competition, string> = {
  none: 'None',
  weak: 'Weak',
  crowded: 'Crowded',
}

export const VERTICALS: Record<Vertical, string> = {
  agriculture: 'Agriculture',
  automotive: 'Automotive',
  biotech_pharma: 'Biotech and pharma',
  climate_energy: 'Climate and energy',
  construction: 'Construction',
  consumer: 'Consumer',
  cybersecurity: 'Cybersecurity',
  defense_space: 'Defense and space',
  developer_tools: 'Developer tools',
  education: 'Education',
  finance: 'Finance',
  food_hospitality: 'Food and hospitality',
  government: 'Government',
  healthcare: 'Healthcare',
  hr_recruiting: 'HR and recruiting',
  insurance: 'Insurance',
  legal: 'Legal',
  logistics: 'Logistics',
  manufacturing: 'Manufacturing',
  marketing_sales: 'Marketing and sales',
  media_entertainment: 'Media and entertainment',
  real_estate: 'Real estate',
  retail_ecommerce: 'Retail and e-commerce',
  robotics_hardware: 'Robotics and hardware',
  travel: 'Travel',
  cross_industry: 'Cross-industry',
  other: 'Other',
}

const regionNames = new Intl.DisplayNames('en', { type: 'region' })

/** The name of a country code, or of the regions EU and WORLD. */
export function placeName(code: string): string {
  if (code === 'WORLD') return 'World'
  return code === 'EU' ? 'European Union' : (regionNames.of(code) ?? code)
}

export function keysOf<T extends string>(labels: Record<T, string>): T[] {
  return Object.keys(labels) as T[]
}
