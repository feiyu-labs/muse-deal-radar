export interface CategoryMeta {
  key: string
  zh: string
  en: string
  accent: string
  priority: number
}

export interface TrackPreset {
  name: string
  description: string
  enabled_categories: string[]
}

export interface UserProfile {
  region: string
  has_foreign_card: boolean
  has_edu_email: boolean
  allow_kyc: boolean
  hide_aff_only: boolean
  min_fit_score: number
  preset: string
  enabled_categories: string[]
  alert_threshold: number
  auto_enqueue_safe: boolean
  include_community_feed: boolean
}

export type ExecStatus = 'idle' | 'queued' | 'running' | 'needs_approval' | 'done' | 'failed'

export interface Deal {
  id: number
  fingerprint: string
  title_zh: string
  title_en: string
  vendor: string
  category: string
  offer_zh: string
  offer_en: string
  value_text: string
  value_usd: number | null
  free_type: string
  conditions_zh: string
  steps: string[]
  regions: string
  region_codes: string[]
  official_url: string
  source_url: string
  clean_url: string
  source_name: string
  sources: string[]
  link_type: string
  had_aff_params: boolean
  verified: boolean
  verification_status: string
  evidence_quote: string
  risk_flags: string[]
  risk_note: string
  requires_card: boolean
  requires_kyc: boolean
  requires_edu: boolean
  is_trial_autorenew: boolean
  value_score: number
  fit_score: number
  fit_reasons: string[]
  auto_claimable: boolean
  exec_priority: 'P0' | 'P1' | 'P2'
  exec_status: ExecStatus
  exec_log: string
  exec_updated_at: string | null
  status: string
  deadline: string | null
  first_seen_at: string
  last_seen_at: string
  last_verified_at: string | null
  is_favorite: boolean
  is_claimed: boolean
  is_ignored: boolean
  user_notes: string
}

export interface AiNewsItem {
  id: number
  fingerprint: string
  title: string
  vendor: string
  summary: string
  url: string
  source_name: string
  importance: number
  published_at: string
  fetched_at: string
  tags: string[]
}

export interface TrialItem {
  id: number
  deal_id: number | null
  service_name: string
  plan_name: string
  card_hint: string
  cancel_url: string
  started_at: string
  renew_at: string
  monthly_cost: string
  status: string
  notes: string
  days_left: number | null
}

export interface CloudMonitor {
  monitor_key: string
  remote_id: string
  name: string
  category: string
  query: string
  cron_expr: string
  status: string
  last_synced_at: string | null
  last_result_count: number
}

export interface ScanEvent {
  stage: string
  step?: number
  total?: number
  message?: string
  timestamp?: string
  scan_in_progress?: boolean
  result?: {
    new_deals: number
    updated_deals: number
    new_news: number
    verified_count: number
  }
}

export interface DashboardSummary {
  kpis: {
    active_total: number
    new_24h: number
    expiring_7d: number
    ai_news_24h: number
    ai_news_total: number
    true_free: number
    high_fit_count: number
    queued_count: number
    approval_count: number
    urgent_trials: number
    active_trials: number
  }
  counts: {
    categories: Record<string, number>
    favorites: number
    expired: number
    claimed: number
    expiring: number
    queue: number
    ai_news: number
  }
  spotlight: Deal | null
  headline_news: AiNewsItem | null
  last_scan: {
    id: number
    tier: string
    started_at: string
    finished_at: string | null
    status: string
    new_deals: number
    updated_deals: number
    new_news: number
  } | null
  profile: UserProfile
  categories: CategoryMeta[]
  presets: Record<string, TrackPreset>
  scheduler: {
    running: boolean
    scan_in_progress: boolean
    next_fast_in_sec: number
    next_full_in_sec: number
    last_run_at: string | null
    cycles_completed: number
  }
  keenable_enabled: boolean
  cloud_monitors: CloudMonitor[]
}
