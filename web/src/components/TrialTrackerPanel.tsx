import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import { AlarmClock, CheckCircle2, ExternalLink, Plus, Trash2, X } from 'lucide-react'
import type { TrialItem } from '../types'

interface Props {
  open: boolean
  trials: TrialItem[]
  onClose: () => void
  onCreate: (payload: {
    service_name: string
    plan_name: string
    card_hint: string
    cancel_url: string
    renew_at: string
    monthly_cost: string
  }) => Promise<void>
  onCancel: (id: number) => Promise<void>
  onDelete: (id: number) => Promise<void>
}

export function TrialTrackerPanel({ open, trials, onClose, onCreate, onCancel, onDelete }: Props) {
  const [serviceName, setServiceName] = useState('')
  const [planName, setPlanName] = useState('免费试用')
  const [renewAt, setRenewAt] = useState(() => {
    const d = new Date()
    d.setDate(d.getDate() + 14)
    return d.toISOString().slice(0, 10)
  })
  const [monthlyCost, setMonthlyCost] = useState('$20/月')
  const [cardHint, setCardHint] = useState('')
  const [cancelUrl, setCancelUrl] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!serviceName.trim() || !renewAt) return
    setSubmitting(true)
    try {
      await onCreate({
        service_name: serviceName.trim(),
        plan_name: planName.trim(),
        card_hint: cardHint.trim(),
        cancel_url: cancelUrl.trim(),
        renew_at: renewAt,
        monthly_cost: monthlyCost.trim(),
      })
      setServiceName('')
      setCardHint('')
      setCancelUrl('')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/45 backdrop-blur-xs"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            className="relative z-10 flex max-h-[86vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-rose-500/15 text-rose-600 dark:text-rose-400">
                  <AlarmClock className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">试用续费提醒</h3>
                  <p className="text-xs text-slate-500">扣费前 3 天首页标红提醒，避免领完试用忘退订</p>
                </div>
              </div>
              <button
                type="button"
                aria-label="关闭"
                onClick={onClose}
                className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5 text-xs">
              <form
                onSubmit={handleAdd}
                className="grid grid-cols-2 gap-2.5 rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/50 sm:grid-cols-3"
              >
                <input
                  type="text"
                  required
                  placeholder="服务名（如 Cursor Pro）*"
                  value={serviceName}
                  onChange={(e) => setServiceName(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <input
                  type="date"
                  required
                  value={renewAt}
                  onChange={(e) => setRenewAt(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <input
                  type="text"
                  placeholder="续费金额（如 $20/月）"
                  value={monthlyCost}
                  onChange={(e) => setMonthlyCost(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <input
                  type="text"
                  placeholder="套餐名称"
                  value={planName}
                  onChange={(e) => setPlanName(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <input
                  type="text"
                  placeholder="绑卡备注（尾号/虚拟卡）"
                  value={cardHint}
                  onChange={(e) => setCardHint(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center justify-center gap-1 rounded-xl bg-rose-600 px-3 py-2 font-bold text-white transition hover:bg-rose-500 disabled:opacity-60"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>添加提醒</span>
                </button>
              </form>

              {trials.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-200 py-10 text-center text-slate-400 dark:border-slate-800">
                  暂无正在监控的试用订阅。可以在上方添加，或在优惠卡片点闹钟图标一键记入。
                </div>
              ) : (
                <div className="space-y-2.5">
                  {trials.map((t) => {
                    const urgent = t.status === 'active' && t.days_left !== null && t.days_left <= 3
                    return (
                      <div
                        key={t.id}
                        className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-3.5 ${
                          t.status === 'cancelled'
                            ? 'border-slate-200/70 bg-slate-50/70 opacity-65 dark:border-slate-800 dark:bg-slate-950/40'
                            : urgent
                              ? 'border-rose-300 bg-rose-50/70 dark:border-rose-500/40 dark:bg-rose-950/30'
                              : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
                        }`}
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-bold text-slate-900 dark:text-white">{t.service_name}</span>
                            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              {t.plan_name || '试用'}
                            </span>
                            {t.status === 'cancelled' ? (
                              <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                                已退订
                              </span>
                            ) : (
                              <span
                                className={`rounded-md px-2 py-0.5 text-[11px] font-bold tabular-nums ${
                                  urgent ? 'bg-rose-600 text-white' : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                                }`}
                              >
                                {t.days_left !== null
                                  ? t.days_left <= 0
                                    ? '今日到期'
                                    : `还剩 ${t.days_left} 天`
                                  : t.renew_at}
                              </span>
                            )}
                          </div>
                          <div className="mt-1 text-[11px] text-slate-500">
                            扣费日：{t.renew_at} · {t.monthly_cost || '金额未填'} {t.card_hint ? `· ${t.card_hint}` : ''}
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5">
                          {t.cancel_url && (
                            <a
                              href={t.cancel_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                            >
                              <span>退订页</span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                          {t.status === 'active' && (
                            <button
                              type="button"
                              onClick={() => onCancel(t.id)}
                              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 font-semibold text-white hover:bg-emerald-500"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              <span>已退订</span>
                            </button>
                          )}
                          <button
                            type="button"
                            aria-label="删除提醒"
                            onClick={() => onDelete(t.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
