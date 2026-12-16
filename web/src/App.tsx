import { AnimatePresence, motion } from 'framer-motion'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  AlarmClock,
  Bot,
  Cloud,
  Command,
  Moon,
  Plus,
  Radar,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Sun,
  Zap,
} from 'lucide-react'
import { api } from './api'
import { AiNewsView } from './components/AiNewsView'
import { CommandPalette } from './components/CommandPalette'
import { DealCard } from './components/DealCard'
import { DetailDrawer } from './components/DetailDrawer'
import { IntakeModal } from './components/IntakeModal'
import { KpiStrip } from './components/KpiStrip'
import { ProfileModal } from './components/ProfileModal'
import { ScanProgressBar } from './components/ScanProgressBar'
import { SpotlightBar } from './components/SpotlightBar'
import { TrialTrackerPanel } from './components/TrialTrackerPanel'
import type { AiNewsItem, DashboardSummary, Deal, ExecStatus, ScanEvent, TrialItem, UserProfile } from './types'

interface Toast {
  id: number
  text: string
}

export default function App() {
  const [dark, setDark] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false
    return localStorage.getItem('muse-radar-theme') === 'dark'
  })

  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [deals, setDeals] = useState<Deal[]>([])
  const [news, setNews] = useState<AiNewsItem[]>([])
  const [trials, setTrials] = useState<TrialItem[]>([])
  const [loading, setLoading] = useState(true)

  const [activeTab, setActiveTab] = useState('latest')
  const [searchQ, setSearchQ] = useState('')
  const [freeType, setFreeType] = useState('all')
  const [sortBy, setSortBy] = useState('fit')
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [showIgnored, setShowIgnored] = useState(false)

  const [scanning, setScanning] = useState(false)
  const [scanEvent, setScanEvent] = useState<ScanEvent | null>(null)

  const [selectedDeal, setSelectedDeal] = useState<Deal | null>(null)
  const [drawerOpenTrial, setDrawerOpenTrial] = useState(false)
  const [intakeOpen, setIntakeOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [trialsOpen, setTrialsOpen] = useState(false)
  const [cmdOpen, setCmdOpen] = useState(false)
  const [toasts, setToasts] = useState<Toast[]>([])

  const pushToast = useCallback((text: string) => {
    const id = Date.now() + Math.random()
    setToasts((prev) => [...prev.slice(-2), { id, text }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 3200)
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('muse-radar-theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCmdOpen((v) => !v)
      } else if (e.key === 'Escape') {
        setCmdOpen(false)
        setIntakeOpen(false)
        setProfileOpen(false)
        setTrialsOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const loadCore = useCallback(async () => {
    try {
      const [dash, tr] = await Promise.all([api.getDashboard(), api.getTrials()])
      setSummary(dash)
      setTrials(tr.trials)
      setScanning(dash.scheduler.scan_in_progress)
    } catch (e) {
      pushToast(`加载失败：${e instanceof Error ? e.message : '网络异常'}`)
    }
  }, [pushToast])

  const loadTabContent = useCallback(async () => {
    try {
      if (activeTab === 'ai_news') {
        const res = await api.getNews(searchQ)
        setNews(res.news)
      } else {
        const res = await api.getDeals({
          tab: activeTab,
          q: searchQ,
          free_type: freeType,
          verified_only: verifiedOnly,
          show_ignored: showIgnored,
          sort: sortBy,
        })
        setDeals(res.deals)
      }
    } catch (e) {
      pushToast(`加载列表失败：${e instanceof Error ? e.message : '网络异常'}`)
    } finally {
      setLoading(false)
    }
  }, [activeTab, searchQ, freeType, verifiedOnly, showIgnored, sortBy, pushToast])

  // Keep latest callbacks in refs so EventSource connects ONCE per mount (zero ERR_ABORTED on tab switch)
  const loadCoreRef = useRef(loadCore)
  const loadTabRef = useRef(loadTabContent)
  const toastRef = useRef(pushToast)
  loadCoreRef.current = loadCore
  loadTabRef.current = loadTabContent
  toastRef.current = pushToast

  useEffect(() => {
    loadCore()
  }, [loadCore])

  useEffect(() => {
    const t = setTimeout(() => {
      loadTabContent()
    }, 100)
    return () => clearTimeout(t)
  }, [loadTabContent])

  useEffect(() => {
    const es = new EventSource('/api/scan/stream')
    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as ScanEvent
        if (data.stage === 'connected') {
          if (data.scan_in_progress) setScanning(true)
          return
        }
        setScanEvent(data)
        if (data.stage === 'done') {
          setScanning(false)
          loadCoreRef.current()
          loadTabRef.current()
          toastRef.current(data.message || '扫描完成')
          setTimeout(() => setScanEvent(null), 5000)
        } else if (data.stage === 'error') {
          setScanning(false)
          toastRef.current(data.message || '扫描出错')
        } else {
          setScanning(true)
        }
      } catch {
        // ignore keepalive
      }
    }
    return () => es.close()
  }, [])

  const handleTriggerScan = async (tier: 'fast' | 'full') => {
    try {
      setScanning(true)
      setScanEvent({
        stage: 'starting',
        step: 1,
        total: 5,
        message: tier === 'fast' ? '正在快速扫描最新 AI 优惠...' : '正在全网扫描并整理中文摘要...',
      })
      await api.triggerScan(tier)
    } catch (e) {
      setScanning(false)
      pushToast(e instanceof Error ? e.message : '启动扫描失败')
    }
  }

  const handleDealAction = async (id: number, action: string) => {
    try {
      const res = await api.dealAction(id, action)
      setDeals((prev) => prev.map((d) => (d.id === id ? res.deal : d)))
      if (selectedDeal?.id === id) setSelectedDeal(res.deal)
      loadCore()
      const labelMap: Record<string, string> = {
        toggle_favorite: res.deal.is_favorite ? '已收藏' : '已取消收藏',
        toggle_claimed: res.deal.is_claimed ? '已标为已领' : '已取消已领标记',
        toggle_ignored: res.deal.is_ignored ? '已隐藏这条优惠' : '已恢复显示',
      }
      if (labelMap[action]) pushToast(labelMap[action])
    } catch (e) {
      pushToast(e instanceof Error ? e.message : '操作失败')
    }
  }

  const handleQueueChange = async (deal: Deal, exec_status?: ExecStatus, exec_priority?: 'P0' | 'P1' | 'P2') => {
    try {
      const res = await api.queueDeal(deal.id, { exec_status, exec_priority })
      setDeals((prev) => prev.map((d) => (d.id === deal.id ? res.deal : d)))
      if (selectedDeal?.id === deal.id) setSelectedDeal(res.deal)
      loadCore()
      const msgMap: Record<string, string> = {
        queued: '已排进 Muse 自动领取队列',
        needs_approval: '已入队（含绑卡或实名门槛，待你点批准后执行）',
        idle: '已移出待领队列',
        done: '已标记领取完成',
      }
      pushToast(msgMap[res.deal.exec_status] || '队列状态已更新')
    } catch (e) {
      pushToast(e instanceof Error ? e.message : '更新队列失败')
    }
  }

  const handleAutoEnqueue = async () => {
    try {
      const res = await api.autoEnqueue(78, true)
      await Promise.all([loadCore(), loadTabContent()])
      pushToast(res.added > 0 ? `已把 ${res.added} 条免绑卡高匹配优惠排给 Muse` : '当前没有新增的可自动领取高分优惠')
    } catch (e) {
      pushToast(e instanceof Error ? e.message : '批量入队失败')
    }
  }

  const handleVerifyDeal = async (id: number) => {
    const res = await api.verifyDeal(id)
    setDeals((prev) => prev.map((d) => (d.id === id ? res.deal : d)))
    if (selectedDeal?.id === id) setSelectedDeal(res.deal)
    loadCore()
    pushToast(res.deal.verified ? '实时核实通过，原文已更新' : '核实完成，活动可能已变动')
  }

  const handleDeleteDeal = async (id: number) => {
    await api.deleteDeal(id)
    setDeals((prev) => prev.filter((d) => d.id !== id))
    loadCore()
    pushToast('已删除记录')
  }

  const handleIntake = async (payload: {
    url: string
    title?: string
    category?: string
    notes?: string
    live_verify: boolean
    enqueue: boolean
  }) => {
    const res = await api.intakeDeal(payload)
    await Promise.all([loadCore(), loadTabContent()])
    setDrawerOpenTrial(false)
    setSelectedDeal(res.deal)
    pushToast(res.is_new ? '链接已核实并保存' : '已更新到已有记录')
  }

  const handleSaveProfile = async (next: Partial<UserProfile>) => {
    const res = await api.saveProfile(next)
    await Promise.all([loadCore(), loadTabContent()])
    pushToast(`已保存设置，并重算了 ${res.rescored} 条优惠的匹配度`)
  }

  const handleCreateTrial = async (payload: {
    deal_id?: number | null
    service_name: string
    plan_name: string
    card_hint: string
    cancel_url: string
    renew_at: string
    monthly_cost: string
  }) => {
    await api.createTrial(payload)
    await Promise.all([loadCore(), loadTabContent()])
    pushToast(`已记入续费提醒：${payload.service_name}（${payload.renew_at}）`)
  }

  const tabs = useMemo(() => {
    const c = summary?.counts
    const cats = c?.categories || {}
    const enabled = new Set(summary?.profile.enabled_categories || [])
    return [
      { key: 'latest', label: '推荐领取', count: summary?.kpis.active_total ?? 0, muted: false },
      { key: 'queue', label: '待 Muse 领取', count: c?.queue ?? 0, muted: false },
      { key: 'ai', label: 'AI 订阅与额度', count: cats.ai ?? 0, muted: !enabled.has('ai') },
      { key: 'ai_news', label: 'AI 动态', count: c?.ai_news ?? 0, muted: false },
      { key: 'vps', label: '云服务', count: cats.vps ?? 0, muted: !enabled.has('vps') },
      { key: 'bank_ucard', label: '银行与 U 卡', count: cats.bank_ucard ?? 0, muted: !enabled.has('bank_ucard') },
      { key: 'crypto', label: '加密活动', count: cats.crypto ?? 0, muted: !enabled.has('crypto') },
      { key: 'software', label: '软件会员', count: cats.software ?? 0, muted: !enabled.has('software') },
      { key: 'expiring', label: '即将截止', count: c?.expiring ?? 0, muted: false },
      { key: 'favorites', label: '收藏', count: c?.favorites ?? 0, muted: false },
      { key: 'claimed', label: '已领', count: c?.claimed ?? 0, muted: false },
      { key: 'expired', label: '已结束', count: c?.expired ?? 0, muted: false },
    ]
  }, [summary])

  const nextScanMins = summary ? Math.max(1, Math.round(summary.scheduler.next_fast_in_sec / 60)) : 30
  const lastRunDisplay = summary?.last_scan?.finished_at
    ? new Date(summary.last_scan.finished_at).toLocaleString('zh-CN', { hour12: false })
    : '等待首次扫描'

  return (
    <div className="min-h-screen bg-[#f6f8fa] text-slate-900 transition-colors dark:bg-[#090d14] dark:text-slate-100">
      <div className="pointer-events-none fixed inset-x-0 top-0 h-72 bg-gradient-to-b from-emerald-500/[0.06] via-teal-500/[0.02] to-transparent dark:from-emerald-500/[0.09]" />
      <div className="bg-radar-grid pointer-events-none fixed inset-x-0 top-0 h-72 [mask-image:linear-gradient(to_bottom,black,transparent)]" />

      <div className="relative mx-auto max-w-6xl px-4 pb-16 pt-5 sm:px-6">
        {/* Header */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-md shadow-emerald-600/20">
              <Radar className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-base font-extrabold tracking-tight text-slate-900 dark:text-white">优惠雷达</h1>
                <span className="hidden text-xs text-slate-400 sm:inline">·</span>
                <span className="hidden text-xs text-slate-500 dark:text-slate-400 sm:inline">
                  每 30 分钟扫描 AI 优惠，每 2 小时全网更新
                </span>
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <span className={`h-1.5 w-1.5 rounded-full ${summary?.keenable_enabled ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                  {summary?.keenable_enabled ? '实时搜索已连通' : '离线源模式'}
                </span>
                {summary && summary.cloud_monitors.length > 0 && (
                  <span className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400">
                    <Cloud className="h-3 w-3" />
                    云端监控运行中（{summary.cloud_monitors.length}）
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="hidden items-center gap-2 rounded-xl border border-slate-200/90 bg-white/85 px-3 py-1.5 text-xs text-slate-500 shadow-2xs transition hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400 sm:inline-flex"
            >
              <Command className="h-3.5 w-3.5" />
              <span>快搜</span>
              <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] dark:bg-slate-800">⌘K</kbd>
            </button>

            <button
              type="button"
              aria-label="切换深浅色"
              onClick={() => setDark((d) => !d)}
              className="rounded-xl border border-slate-200/90 bg-white/85 p-2 text-slate-600 shadow-2xs transition hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200/90 bg-emerald-50/90 px-3 py-1.5 text-xs font-semibold text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-950/50 dark:text-emerald-300">
              <span className="relative flex h-2 w-2">
                <span className="animate-radar-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
              </span>
              <span>{scanning ? '扫描中' : '值守中'}</span>
            </div>
          </div>
        </header>

        <main className="mt-5 space-y-4">
          {summary && (
            <>
              <KpiStrip kpis={summary.kpis} onJumpTab={(t) => setActiveTab(t)} onOpenTrials={() => setTrialsOpen(true)} />
              <SpotlightBar
                spotlight={summary.spotlight}
                headlineNews={summary.headline_news}
                newsTotal={summary.kpis.ai_news_total}
                onSelectDeal={(d) => {
                  setDrawerOpenTrial(false)
                  setSelectedDeal(d)
                }}
                onOpenNews={() => setActiveTab('ai_news')}
              />
            </>
          )}

          {/* Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div className="flex flex-wrap items-center gap-2">
              <motion.button
                type="button"
                whileTap={{ scale: 0.97 }}
                disabled={scanning}
                onClick={() => handleTriggerScan('full')}
                className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm shadow-emerald-600/25 transition hover:bg-emerald-500 disabled:opacity-65"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${scanning ? 'animate-spin' : ''}`} />
                <span>{scanning ? '扫描中...' : '立即扫描'}</span>
              </motion.button>

              <motion.button
                type="button"
                whileTap={{ scale: 0.97 }}
                disabled={scanning}
                onClick={() => handleTriggerScan('fast')}
                className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50/80 px-3.5 py-2 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-100/80 disabled:opacity-60 dark:border-emerald-500/30 dark:bg-emerald-950/40 dark:text-emerald-300"
              >
                <Zap className="h-3.5 w-3.5" />
                <span>AI 快扫</span>
              </motion.button>

              <button
                type="button"
                onClick={handleAutoEnqueue}
                className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50/80 px-3.5 py-2 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100/80 dark:border-indigo-500/30 dark:bg-indigo-950/40 dark:text-indigo-300"
              >
                <Bot className="h-3.5 w-3.5" />
                <span>一键派给 Muse</span>
              </button>

              <button
                type="button"
                onClick={() => setIntakeOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-2xs transition hover:border-slate-300 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>提交链接</span>
              </button>

              <button
                type="button"
                onClick={() => setProfileOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-2xs transition hover:border-slate-300 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                <span>偏好设置</span>
              </button>

              <button
                type="button"
                onClick={() => setTrialsOpen(true)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold shadow-2xs transition ${
                  (summary?.kpis.urgent_trials ?? 0) > 0
                    ? 'border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-500/40 dark:bg-rose-950/40 dark:text-rose-300'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200'
                }`}
              >
                <AlarmClock className="h-3.5 w-3.5" />
                <span>续费提醒</span>
                {(summary?.kpis.active_trials ?? 0) > 0 && (
                  <span className="rounded-full bg-rose-600 px-1.5 py-0.2 text-[10px] font-bold text-white tabular-nums">
                    {summary?.kpis.active_trials}
                  </span>
                )}
              </button>
            </div>

            <div className="text-[11px] text-slate-400 tabular-nums">
              上次更新：{lastRunDisplay} · 约 {nextScanMins} 分钟后自动扫
            </div>
          </div>

          <ScanProgressBar active={scanning} event={scanEvent} />

          {/* Tabs */}
          <nav className="flex flex-wrap items-center gap-1.5 pt-1">
            {tabs.map((tab) => {
              const isActive = activeTab === tab.key
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setActiveTab(tab.key)}
                  className={`relative inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                    isActive
                      ? 'text-white dark:text-slate-950'
                      : tab.muted
                        ? 'border border-dashed border-slate-200 bg-white/50 text-slate-400 hover:text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-500'
                        : 'border border-slate-200/80 bg-white/90 text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId="activeTabPill"
                      transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                      className="absolute inset-0 rounded-full bg-slate-900 shadow-sm dark:bg-emerald-400"
                    />
                  )}
                  <span className="relative z-10">{tab.label}</span>
                  <span
                    className={`relative z-10 rounded-full px-1.5 py-0.2 text-[10px] tabular-nums ${
                      isActive
                        ? 'bg-white/20 text-white dark:bg-slate-950/20 dark:text-slate-950'
                        : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
                    }`}
                  >
                    {tab.count}
                  </span>
                </button>
              )
            })}
          </nav>

          {/* Queue Context Banner */}
          {activeTab === 'queue' && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200/80 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-900 dark:border-indigo-500/25 dark:bg-indigo-950/35 dark:text-indigo-200">
              <div>
                <strong>Muse 执行顺序：</strong>先处理「等你确认」，再按 P0 → P1 → P2 顺序用你登录好的浏览器逐个领取。遇到验证码、登录失效或绑卡会自动暂停通知你。
              </div>
              <button
                type="button"
                onClick={handleAutoEnqueue}
                className="shrink-0 rounded-xl bg-indigo-600 px-3 py-1.5 font-bold text-white hover:bg-indigo-500"
              >
                补充高分免绑卡任务
              </button>
            </div>
          )}

          {/* Filters */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder={activeTab === 'ai_news' ? '搜索模型或厂商动态...' : '搜索品牌、活动、地区或条件...'}
                className="w-full rounded-2xl border border-slate-200/90 bg-white py-2.5 pl-10 pr-4 text-xs text-slate-900 shadow-2xs outline-none transition focus:border-emerald-500 dark:border-slate-800 dark:bg-slate-900 dark:text-white"
              />
            </div>

            {activeTab !== 'ai_news' && (
              <>
                <select
                  value={freeType}
                  onChange={(e) => setFreeType(e.target.value)}
                  className="rounded-xl border border-slate-200/90 bg-white px-3 py-2.5 text-xs font-medium text-slate-700 outline-none focus:border-emerald-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                >
                  <option value="all">全部类型</option>
                  <option value="免费领">免费领</option>
                  <option value="免费额度">免费额度</option>
                  <option value="免费试用">免费试用</option>
                  <option value="折扣优惠">折扣优惠</option>
                  <option value="充值/返现">充值/返现</option>
                  <option value="奖池瓜分">奖池瓜分</option>
                </select>

                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  className="rounded-xl border border-slate-200/90 bg-white px-3 py-2.5 text-xs font-medium text-slate-700 outline-none focus:border-emerald-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                >
                  <option value="fit">最适合你</option>
                  <option value="priority">按执行优先级</option>
                  <option value="value">优惠力度最高</option>
                  <option value="newest">最新发现</option>
                  <option value="ending">即将截止</option>
                </select>

                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200/90 bg-white px-3 py-2.5 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={verifiedOnly}
                    onChange={(e) => setVerifiedOnly(e.target.checked)}
                    className="h-3.5 w-3.5 accent-emerald-600"
                  />
                  <span>只看已核实</span>
                </label>

                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200/90 bg-white px-3 py-2.5 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={showIgnored}
                    onChange={(e) => setShowIgnored(e.target.checked)}
                    className="h-3.5 w-3.5 accent-emerald-600"
                  />
                  <span>含已隐藏</span>
                </label>
              </>
            )}
          </div>

          {/* Grid */}
          {activeTab === 'ai_news' ? (
            <AiNewsView items={news} />
          ) : loading ? (
            <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
              {Array.from({ length: 6 }).map((_, i) => (
                <div
                  key={i}
                  className="h-48 animate-pulse rounded-2xl border border-slate-200/70 bg-white/80 p-4 dark:border-slate-800 dark:bg-slate-900/60"
                />
              ))}
            </div>
          ) : deals.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-slate-200 bg-white/70 py-16 text-center dark:border-slate-800 dark:bg-slate-900/40">
              <p className="text-sm font-semibold text-slate-500 dark:text-slate-400">
                {activeTab === 'queue' ? '队列里还没有任务' : '当前筛选下没有匹配的活动'}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                {activeTab === 'queue'
                  ? '点卡片上的「派给 Muse」或上方「一键派给 Muse」即可安排领取'
                  : '可以取消「只看已核实」、换个分类，或点「立即扫描」更新'}
              </p>
            </div>
          ) : (
            <motion.div layout className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
              <AnimatePresence mode="popLayout">
                {deals.map((deal) => (
                  <DealCard
                    key={deal.id}
                    deal={deal}
                    onSelect={(d) => {
                      setDrawerOpenTrial(false)
                      setSelectedDeal(d)
                    }}
                    onAction={handleDealAction}
                    onQueueToggle={(d, st) => handleQueueChange(d, st)}
                    onSetTrial={(d) => {
                      setDrawerOpenTrial(true)
                      setSelectedDeal(d)
                    }}
                  />
                ))}
              </AnimatePresence>
            </motion.div>
          )}
        </main>
      </div>

      {/* Drawers & Modals */}
      <DetailDrawer
        deal={selectedDeal}
        defaultOpenTrial={drawerOpenTrial}
        onClose={() => setSelectedDeal(null)}
        onAction={handleDealAction}
        onQueueChange={(d, st, prio) => handleQueueChange(d, st, prio)}
        onVerify={handleVerifyDeal}
        onDelete={handleDeleteDeal}
        onCreateTrial={handleCreateTrial}
      />

      {summary && (
        <>
          <IntakeModal
            open={intakeOpen}
            categories={summary.categories}
            onClose={() => setIntakeOpen(false)}
            onSubmit={handleIntake}
          />
          <ProfileModal
            open={profileOpen}
            profile={summary.profile}
            categories={summary.categories}
            presets={summary.presets}
            monitors={summary.cloud_monitors}
            keenableEnabled={summary.keenable_enabled}
            onClose={() => setProfileOpen(false)}
            onSaveProfile={handleSaveProfile}
            onMonitorsUpdated={loadCore}
          />
        </>
      )}

      <TrialTrackerPanel
        open={trialsOpen}
        trials={trials}
        onClose={() => setTrialsOpen(false)}
        onCreate={handleCreateTrial}
        onCancel={async (id) => {
          await api.cancelTrial(id)
          await loadCore()
          pushToast('已标为退订')
        }}
        onDelete={async (id) => {
          await api.deleteTrial(id)
          await loadCore()
          pushToast('已删除提醒')
        }}
      />

      <CommandPalette
        open={cmdOpen}
        deals={deals}
        onClose={() => setCmdOpen(false)}
        onSelectDeal={(d) => {
          setDrawerOpenTrial(false)
          setSelectedDeal(d)
        }}
        onTriggerScan={handleTriggerScan}
        onOpenIntake={() => setIntakeOpen(true)}
        onOpenProfile={() => setProfileOpen(true)}
        onOpenTrials={() => setTrialsOpen(true)}
      />

      {/* Toasts */}
      <div className="pointer-events-none fixed bottom-5 right-5 z-50 flex flex-col gap-2">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: 16, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 10, scale: 0.96 }}
              className="rounded-xl border border-slate-200/80 bg-slate-900/95 px-4 py-2.5 text-xs font-semibold text-white shadow-xl backdrop-blur-md dark:border-slate-700 dark:bg-white dark:text-slate-950"
            >
              {t.text}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  )
}
