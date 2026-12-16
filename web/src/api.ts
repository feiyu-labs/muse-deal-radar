import type { AiNewsItem, DashboardSummary, Deal, ExecStatus, TrialItem, UserProfile } from './types'

async function apiJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || data.message || `请求失败 (${res.status})`)
  }
  return data as T
}

export const api = {
  getDashboard: () => apiJson<DashboardSummary>('/api/dashboard'),

  getDeals: (params: {
    tab: string
    q?: string
    free_type?: string
    verified_only?: boolean
    show_ignored?: boolean
    sort?: string
  }) => {
    const sp = new URLSearchParams()
    sp.set('tab', params.tab)
    if (params.q) sp.set('q', params.q)
    if (params.free_type && params.free_type !== 'all') sp.set('free_type', params.free_type)
    if (params.verified_only) sp.set('verified_only', '1')
    if (params.show_ignored) sp.set('show_ignored', '1')
    if (params.sort) sp.set('sort', params.sort)
    return apiJson<{ deals: Deal[]; total: number }>(`/api/deals?${sp.toString()}`)
  },

  getNews: (q?: string) => {
    const sp = new URLSearchParams()
    if (q) sp.set('q', q)
    return apiJson<{ news: AiNewsItem[]; total: number }>(`/api/news?${sp.toString()}`)
  },

  triggerScan: (tier: 'fast' | 'full') =>
    apiJson<{ ok: boolean; started?: boolean; busy?: boolean; message?: string }>('/api/scan', {
      method: 'POST',
      body: JSON.stringify({ tier }),
    }),

  dealAction: (id: number, action: string, extra?: Record<string, unknown>) =>
    apiJson<{ ok: boolean; deal: Deal }>(`/api/deals/${id}/action`, {
      method: 'POST',
      body: JSON.stringify({ action, ...extra }),
    }),

  queueDeal: (id: number, payload?: { exec_status?: ExecStatus; exec_priority?: 'P0' | 'P1' | 'P2'; exec_log?: string }) =>
    apiJson<{ ok: boolean; deal: Deal }>(`/api/deals/${id}/queue`, {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),

  autoEnqueue: (min_fit = 80, safe_only = true) =>
    apiJson<{ ok: boolean; added: number }>('/api/queue/auto-enqueue', {
      method: 'POST',
      body: JSON.stringify({ min_fit, safe_only }),
    }),

  verifyDeal: (id: number) =>
    apiJson<{ ok: boolean; deal: Deal; verification: Record<string, unknown> }>(`/api/deals/${id}/verify`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),

  deleteDeal: (id: number) =>
    apiJson<{ ok: boolean }>(`/api/deals/${id}`, { method: 'DELETE' }),

  intakeDeal: (payload: { url: string; title?: string; category?: string; notes?: string; live_verify?: boolean; enqueue?: boolean }) =>
    apiJson<{ ok: boolean; deal: Deal; is_new: boolean; verification: Record<string, unknown> }>('/api/intake', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getTrials: () => apiJson<{ trials: TrialItem[] }>('/api/trials'),

  createTrial: (payload: {
    deal_id?: number | null
    service_name: string
    plan_name?: string
    card_hint?: string
    cancel_url?: string
    renew_at: string
    monthly_cost?: string
    notes?: string
  }) =>
    apiJson<{ ok: boolean; trial: TrialItem }>('/api/trials', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  cancelTrial: (id: number) =>
    apiJson<{ ok: boolean }>(`/api/trials/${id}/cancel`, { method: 'POST', body: '{}' }),

  deleteTrial: (id: number) =>
    apiJson<{ ok: boolean }>(`/api/trials/${id}`, { method: 'DELETE' }),

  saveProfile: (profile: Partial<UserProfile>) =>
    apiJson<{ ok: boolean; profile: UserProfile; rescored: number }>('/api/profile', {
      method: 'POST',
      body: JSON.stringify(profile),
    }),

  bootstrapMonitors: () =>
    apiJson<{ ok: boolean; monitors: unknown[]; error?: string }>('/api/monitors/bootstrap', {
      method: 'POST',
      body: '{}',
    }),
}
