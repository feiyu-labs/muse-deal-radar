import { motion } from 'framer-motion'
import { BellRing, Bot, CalendarClock, Gift, Sparkles } from 'lucide-react'
import type { DashboardSummary } from '../types'

interface Props {
  kpis: DashboardSummary['kpis']
  onJumpTab: (tab: string) => void
  onOpenTrials: () => void
}

export function KpiStrip({ kpis, onJumpTab, onOpenTrials }: Props) {
  const cards = [
    {
      label: '可领优惠',
      value: kpis.active_total,
      sub: `高匹配 ${kpis.high_fit_count} 条`,
      icon: Gift,
      color: 'text-emerald-600 dark:text-emerald-400',
      bg: 'bg-emerald-500/10',
      onClick: () => onJumpTab('latest'),
    },
    {
      label: '今日新增',
      value: kpis.new_24h,
      sub: `免费可领 ${kpis.true_free} 条`,
      icon: Sparkles,
      color: 'text-teal-600 dark:text-teal-400',
      bg: 'bg-teal-500/10',
      onClick: () => onJumpTab('latest'),
    },
    {
      label: '一周内截止',
      value: kpis.expiring_7d,
      sub: kpis.expiring_7d > 0 ? '建议先领' : '暂无临期',
      icon: CalendarClock,
      color: 'text-amber-600 dark:text-amber-400',
      bg: 'bg-amber-500/10',
      onClick: () => onJumpTab('expiring'),
    },
    {
      label: '待 Muse 领取',
      value: kpis.queued_count,
      sub: kpis.approval_count > 0 ? `${kpis.approval_count} 条等你确认` : '按优先级排队',
      icon: Bot,
      color: 'text-indigo-600 dark:text-indigo-400',
      bg: 'bg-indigo-500/10',
      alert: kpis.approval_count > 0,
      onClick: () => onJumpTab('queue'),
    },
    {
      label: '续费提醒',
      value: kpis.active_trials,
      sub: kpis.urgent_trials > 0 ? `${kpis.urgent_trials} 项快扣费` : '暂无临近扣费',
      icon: BellRing,
      color: kpis.urgent_trials > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-600 dark:text-slate-300',
      bg: kpis.urgent_trials > 0 ? 'bg-rose-500/12' : 'bg-slate-500/10',
      alert: kpis.urgent_trials > 0,
      onClick: onOpenTrials,
    },
  ]

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {cards.map((c, idx) => {
        const Icon = c.icon
        return (
          <motion.button
            key={c.label}
            type="button"
            onClick={c.onClick}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.28, delay: idx * 0.035, ease: [0.22, 1, 0.36, 1] }}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.985 }}
            className={`group relative overflow-hidden rounded-2xl border p-4 text-left transition-shadow ${
              c.alert
                ? 'border-rose-300/80 bg-rose-50/70 shadow-sm shadow-rose-500/10 dark:border-rose-500/40 dark:bg-rose-950/30'
                : 'border-slate-200/80 bg-white/90 shadow-xs hover:border-slate-300/90 hover:shadow-md dark:border-slate-800/90 dark:bg-slate-900/75 dark:hover:border-slate-700'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{c.label}</span>
              <span className={`inline-flex h-7 w-7 items-center justify-center rounded-lg ${c.bg} ${c.color}`}>
                <Icon className="h-3.5 w-3.5" />
              </span>
            </div>
            <div className="mt-2">
              <span className="tabular-nums text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                {c.value}
              </span>
            </div>
            <div
              className={`mt-1 truncate text-[11px] font-medium ${
                c.alert ? 'text-rose-600 dark:text-rose-300' : 'text-slate-400 dark:text-slate-500'
              }`}
            >
              {c.sub}
            </div>
          </motion.button>
        )
      })}
    </div>
  )
}
