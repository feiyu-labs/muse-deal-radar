import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import {
  AlarmClock,
  Bot,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Star,
  Trash2,
  X,
} from 'lucide-react'
import type { Deal, ExecStatus } from '../types'

interface Props {
  deal: Deal | null
  defaultOpenTrial?: boolean
  onClose: () => void
  onAction: (id: number, action: string) => void
  onQueueChange: (deal: Deal, status: ExecStatus, priority?: 'P0' | 'P1' | 'P2') => Promise<void>
  onVerify: (id: number) => Promise<void>
  onDelete: (id: number) => void
  onCreateTrial: (payload: {
    deal_id: number
    service_name: string
    plan_name: string
    card_hint: string
    cancel_url: string
    renew_at: string
    monthly_cost: string
  }) => Promise<void>
}

export function DetailDrawer({
  deal,
  defaultOpenTrial = false,
  onClose,
  onAction,
  onQueueChange,
  onVerify,
  onDelete,
  onCreateTrial,
}: Props) {
  const [verifying, setVerifying] = useState(false)
  const [showTrialForm, setShowTrialForm] = useState(defaultOpenTrial)
  const [renewAt, setRenewAt] = useState(() => {
    const d = new Date()
    d.setDate(d.getDate() + 28)
    return d.toISOString().slice(0, 10)
  })
  const [cardHint, setCardHint] = useState('')
  const [monthlyCost, setMonthlyCost] = useState('$20/月')
  const [savingTrial, setSavingTrial] = useState(false)

  useEffect(() => {
    setShowTrialForm(defaultOpenTrial)
  }, [deal?.id, defaultOpenTrial])

  useEffect(() => {
    if (!deal) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [deal, onClose])

  const handleVerify = async () => {
    if (!deal) return
    setVerifying(true)
    try {
      await onVerify(deal.id)
    } finally {
      setVerifying(false)
    }
  }

  const handleSaveTrial = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!deal || !renewAt) return
    setSavingTrial(true)
    try {
      await onCreateTrial({
        deal_id: deal.id,
        service_name: deal.vendor || deal.title_zh.slice(0, 28),
        plan_name: deal.value_text || deal.free_type,
        card_hint: cardHint,
        cancel_url: deal.official_url || deal.clean_url,
        renew_at: renewAt,
        monthly_cost: monthlyCost,
      })
      setShowTrialForm(false)
    } finally {
      setSavingTrial(false)
    }
  }

  return (
    <AnimatePresence>
      {deal && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-slate-950/35 backdrop-blur-xs"
          />
          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', stiffness: 360, damping: 34 }}
            className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-slate-200/80 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-950"
          >
            {/* Header */}
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-6 py-4 dark:border-slate-800/80">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="rounded-md bg-emerald-500/12 px-2 py-0.5 font-semibold text-emerald-700 dark:text-emerald-300">
                    {deal.vendor || '官方活动'}
                  </span>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {deal.free_type}
                  </span>
                  {deal.verified ? (
                    <span className="inline-flex items-center gap-1 font-semibold text-emerald-600 dark:text-emerald-400">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      已核实
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 font-medium text-amber-600 dark:text-amber-400">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      待核实
                    </span>
                  )}
                </div>
                <h2 className="mt-1.5 text-lg font-bold leading-snug text-slate-900 dark:text-white">
                  {deal.title_zh}
                </h2>
              </div>
              <button
                type="button"
                aria-label="关闭详情"
                onClick={onClose}
                className="rounded-xl p-2 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Body */}
            <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
              {/* Muse Execution Control Box */}
              <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/55 p-4 dark:border-indigo-500/25 dark:bg-indigo-950/25">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-xs font-bold text-indigo-900 dark:text-indigo-200">
                    <Bot className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                    <span>派给 Muse 自动领取（{deal.exec_priority} 优先级）</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {(['P0', 'P1', 'P2'] as const).map((p) => (
                      <button
                        key={p}
                        type="button"
                        onClick={() =>
                          onQueueChange(
                            deal,
                            deal.exec_status === 'idle' ? (deal.auto_claimable ? 'queued' : 'needs_approval') : deal.exec_status,
                            p
                          )
                        }
                        className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-bold transition ${
                          deal.exec_priority === p
                            ? 'bg-indigo-600 text-white'
                            : 'bg-white/80 text-slate-500 hover:bg-white dark:bg-slate-900 dark:text-slate-400'
                        }`}
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {deal.auto_claimable
                    ? '免绑卡、免实名且直达官网，入队后 Muse 可直接用你已登录的浏览器去领。'
                    : '涉及绑卡、实名或试用扣费，Muse 会先停在「等你确认」，批准后再动手。'}
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {deal.exec_status === 'needs_approval' ? (
                    <button
                      type="button"
                      onClick={() => onQueueChange(deal, 'queued')}
                      className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-500"
                    >
                      批准 Muse 执行
                    </button>
                  ) : deal.exec_status === 'queued' ? (
                    <button
                      type="button"
                      onClick={() => onQueueChange(deal, 'idle')}
                      className="rounded-xl border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    >
                      移出队列
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => onQueueChange(deal, deal.auto_claimable ? 'queued' : 'needs_approval')}
                      className="rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-500"
                    >
                      {deal.auto_claimable ? '加入自动领取队列' : '加入队列（待确认）'}
                    </button>
                  )}
                  {deal.exec_log && <span className="text-[11px] text-indigo-700 dark:text-indigo-300">{deal.exec_log}</span>}
                </div>
              </div>

              {/* Scores */}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-2xl border border-emerald-200/80 bg-emerald-50/60 p-3.5 dark:border-emerald-500/25 dark:bg-emerald-950/25">
                  <div className="text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">适合你的程度</div>
                  <div className="mt-1 flex items-baseline gap-1.5">
                    <span className="tabular-nums text-3xl font-extrabold text-emerald-700 dark:text-emerald-300">
                      {deal.fit_score}
                    </span>
                    <span className="text-xs text-emerald-600/70">/ 100</span>
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-200/80 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-900/70">
                  <div className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">优惠力度</div>
                  <div className="mt-1 flex items-baseline gap-1.5">
                    <span className="tabular-nums text-3xl font-extrabold text-slate-900 dark:text-white">
                      {deal.value_score}
                    </span>
                    <span className="truncate text-xs text-slate-400">{deal.value_text}</span>
                  </div>
                </div>
              </div>

              {/* Tags */}
              <div className="flex flex-wrap gap-1.5">
                {deal.fit_reasons.map((r) => (
                  <span
                    key={r}
                    className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    {r}
                  </span>
                ))}
                {deal.risk_flags.map((f) => (
                  <span
                    key={f}
                    className="rounded-lg bg-amber-500/12 px-2.5 py-1 text-xs font-semibold text-amber-700 dark:text-amber-300"
                  >
                    注意：{f}
                  </span>
                ))}
              </div>

              {/* Offer & Conditions */}
              <div className="rounded-2xl border border-slate-200/80 bg-slate-50/60 p-4 dark:border-slate-800 dark:bg-slate-900/60">
                <h3 className="text-xs font-bold text-slate-500">活动说明</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-800 dark:text-slate-200">{deal.offer_zh}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-200/60 pt-3 text-xs text-slate-600 dark:border-slate-800 dark:text-slate-300">
                  <div>
                    <span className="text-slate-400">适用地区：</span>
                    <span className="font-semibold">{deal.regions}</span>
                  </div>
                  <div>
                    <span className="text-slate-400">截止日期：</span>
                    <span className="font-semibold">{deal.deadline || '未公布'}</span>
                  </div>
                  <div className="col-span-2">
                    <span className="text-slate-400">领取条件：</span>
                    <span>{deal.conditions_zh}</span>
                  </div>
                </div>
              </div>

              {/* Evidence */}
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-200">
                    <FileCheck2 className="h-4 w-4 text-emerald-600" />
                    <span>官网原文摘录</span>
                  </div>
                  <button
                    type="button"
                    disabled={verifying}
                    onClick={handleVerify}
                    className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-emerald-600 disabled:opacity-60 dark:bg-slate-800"
                  >
                    {verifying ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                    <span>{verifying ? '核实中...' : '实时复核'}</span>
                  </button>
                </div>
                <blockquote className="mt-2.5 border-l-2 border-emerald-400/70 pl-3 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  {deal.evidence_quote || '暂未抓取到原文条款，点右上角「实时复核」立即检查。'}
                </blockquote>
                {deal.last_verified_at && (
                  <p className="mt-2 text-[11px] text-slate-400">上次核实：{deal.last_verified_at.replace('T', ' ').slice(0, 16)}</p>
                )}
              </div>

              {/* Steps */}
              <div>
                <h3 className="text-xs font-bold text-slate-500">领取步骤</h3>
                <ol className="mt-2.5 space-y-2">
                  {deal.steps.map((step, i) => (
                    <li
                      key={i}
                      className="flex items-start gap-2.5 rounded-xl border border-slate-200/70 bg-white p-3 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                    >
                      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 font-mono text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                        {i + 1}
                      </span>
                      <span>{step}</span>
                    </li>
                  ))}
                </ol>
              </div>

              {/* Trial Alarm */}
              <div className="rounded-2xl border border-rose-200/80 bg-rose-50/50 p-4 dark:border-rose-500/25 dark:bg-rose-950/20">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-bold text-rose-700 dark:text-rose-300">
                    <AlarmClock className="h-4 w-4" />
                    <span>试用续费提醒</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowTrialForm((v) => !v)}
                    className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-rose-500"
                  >
                    {showTrialForm ? '收起' : '+ 记下扣费日'}
                  </button>
                </div>
                {showTrialForm && (
                  <form onSubmit={handleSaveTrial} className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                    <div>
                      <label className="mb-1 block text-[11px] text-slate-500">到期扣费日</label>
                      <input
                        type="date"
                        required
                        value={renewAt}
                        onChange={(e) => setRenewAt(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-slate-500">续费金额</label>
                      <input
                        type="text"
                        value={monthlyCost}
                        onChange={(e) => setMonthlyCost(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    </div>
                    <div className="col-span-2">
                      <label className="mb-1 block text-[11px] text-slate-500">绑卡备注（可选）</label>
                      <input
                        type="text"
                        placeholder="比如虚拟卡尾号 4242，方便提前锁卡"
                        value={cardHint}
                        onChange={(e) => setCardHint(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={savingTrial}
                      className="col-span-2 rounded-xl bg-rose-600 py-2 font-semibold text-white transition hover:bg-rose-500 disabled:opacity-60"
                    >
                      {savingTrial ? '保存中...' : '保存提醒并标为已领'}
                    </button>
                  </form>
                )}
              </div>

              <div className="text-xs text-slate-400">
                来源：{deal.sources.join(' · ') || deal.source_name}
                {deal.had_aff_params ? '（已自动去掉推广参数）' : ''}
              </div>
            </div>

            {/* Footer */}
            <div className="flex items-center justify-between gap-2 border-t border-slate-100 bg-slate-50/80 px-6 py-3.5 dark:border-slate-800 dark:bg-slate-900/80">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => onAction(deal.id, 'toggle_favorite')}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                    deal.is_favorite
                      ? 'border-amber-300 bg-amber-50 text-amber-700 dark:border-amber-500/40 dark:bg-amber-950/40 dark:text-amber-300'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  <Star className={`h-3.5 w-3.5 ${deal.is_favorite ? 'fill-current' : ''}`} />
                  {deal.is_favorite ? '已收藏' : '收藏'}
                </button>
                <button
                  type="button"
                  onClick={() => onAction(deal.id, 'toggle_claimed')}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                    deal.is_claimed
                      ? 'border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-950/40 dark:text-emerald-300'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                  }`}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {deal.is_claimed ? '已领' : '标为已领'}
                </button>
                <button
                  type="button"
                  aria-label="删除"
                  title="删除这条记录"
                  onClick={() => {
                    onDelete(deal.id)
                    onClose()
                  }}
                  className="rounded-xl p-2 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <a
                href={deal.official_url || deal.clean_url || deal.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm shadow-emerald-600/20 transition hover:bg-emerald-500"
              >
                <span>打开页面</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  )
}
