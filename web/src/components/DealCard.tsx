import { motion } from 'framer-motion'
import {
  AlarmClock,
  Bot,
  Calendar,
  Check,
  ChevronRight,
  ExternalLink,
  EyeOff,
  ShieldAlert,
  ShieldCheck,
  Star,
} from 'lucide-react'
import type { Deal, ExecStatus } from '../types'

interface Props {
  deal: Deal
  onSelect: (deal: Deal) => void
  onAction: (id: number, action: string) => void
  onQueueToggle: (deal: Deal, status?: ExecStatus) => void
  onSetTrial: (deal: Deal) => void
}

const CAT_BADGE: Record<string, { label: string; cls: string }> = {
  ai: {
    label: 'AI 额度',
    cls: 'bg-emerald-500/12 text-emerald-700 border-emerald-500/20 dark:text-emerald-300',
  },
  vps: {
    label: '云服务',
    cls: 'bg-sky-500/12 text-sky-700 border-sky-500/20 dark:text-sky-300',
  },
  bank_ucard: {
    label: '银行 / U 卡',
    cls: 'bg-violet-500/12 text-violet-700 border-violet-500/20 dark:text-violet-300',
  },
  crypto: {
    label: '加密活动',
    cls: 'bg-amber-500/12 text-amber-700 border-amber-500/20 dark:text-amber-300',
  },
  software: {
    label: '软件会员',
    cls: 'bg-rose-500/12 text-rose-700 border-rose-500/20 dark:text-rose-300',
  },
}

const EXEC_BADGE: Record<string, { label: string; cls: string }> = {
  queued: { label: '排队待领', cls: 'bg-indigo-600 text-white hover:bg-indigo-500' },
  running: { label: 'Muse 领取中', cls: 'bg-emerald-600 text-white' },
  needs_approval: { label: '等你确认', cls: 'bg-amber-500 text-white hover:bg-amber-400' },
  done: { label: 'Muse 已领', cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300' },
  failed: { label: '领取失败', cls: 'bg-rose-500/15 text-rose-700 dark:text-rose-300' },
}

export function DealCard({ deal, onSelect, onAction, onQueueToggle, onSetTrial }: Props) {
  const cat = CAT_BADGE[deal.category] || CAT_BADGE.ai
  const primaryLink = deal.official_url || deal.clean_url || deal.source_url
  const execMeta = EXEC_BADGE[deal.exec_status]

  const fitTone =
    deal.fit_score >= 80
      ? 'bg-emerald-500/14 text-emerald-700 ring-emerald-500/25 dark:text-emerald-300'
      : deal.fit_score >= 60
        ? 'bg-amber-500/14 text-amber-700 ring-amber-500/25 dark:text-amber-300'
        : 'bg-slate-500/12 text-slate-600 ring-slate-500/20 dark:text-slate-400'

  return (
    <motion.article
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.97 }}
      transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
      className={`group relative flex flex-col justify-between rounded-2xl border p-4 transition-all ${
        deal.is_ignored
          ? 'border-slate-200/60 bg-slate-100/70 opacity-60 dark:border-slate-800/60 dark:bg-slate-900/40'
          : 'border-slate-200/85 bg-white shadow-xs hover:-translate-y-0.5 hover:border-emerald-300/80 hover:shadow-lg hover:shadow-slate-900/5 dark:border-slate-800/90 dark:bg-slate-900/85 dark:hover:border-emerald-500/40'
      }`}
    >
      <div>
        {/* Top Metadata */}
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold ${cat.cls}`}>
              {cat.label}
            </span>
            <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {deal.free_type}
            </span>
            {deal.verified ? (
              <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                <ShieldCheck className="h-3 w-3" />
                已核实
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/12 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                <ShieldAlert className="h-3 w-3" />
                待核实
              </span>
            )}
            {deal.auto_claimable && (
              <span className="rounded-md bg-indigo-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700 dark:text-indigo-300">
                可自动领
              </span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {deal.exec_priority}
            </span>
            <div
              title={`匹配度 ${deal.fit_score} · 活动分 ${deal.value_score}`}
              className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-xs font-bold tabular-nums ring-1 ${fitTone}`}
            >
              <span>{deal.fit_score}</span>
            </div>
          </div>
        </div>

        {/* Title & Concise Summary */}
        <button type="button" onClick={() => onSelect(deal)} className="mt-2.5 block w-full text-left">
          <h3 className="line-clamp-2 text-[15px] font-bold leading-snug text-slate-900 transition-colors group-hover:text-emerald-700 dark:text-white dark:group-hover:text-emerald-300">
            {deal.title_zh}
          </h3>
          <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            {deal.offer_zh || deal.conditions_zh}
          </p>
        </button>

        {/* Value + Deadline + Fit Tags */}
        <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
          <span className="rounded-lg bg-emerald-500/10 px-2.5 py-0.5 font-bold text-emerald-700 dark:text-emerald-300">
            {deal.value_text || '限时福利'}
          </span>
          <span className="inline-flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
            <Calendar className="h-3 w-3 opacity-70" />
            {deal.deadline ? `截止 ${deal.deadline}` : '长期或未公布'}
          </span>
          {deal.fit_reasons.slice(0, 3).map((reason) => (
            <span
              key={reason}
              className="rounded-md bg-slate-100/90 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800/90 dark:text-slate-300"
            >
              {reason}
            </span>
          ))}
        </div>

        {deal.exec_log && (
          <div className="mt-2 rounded-lg bg-indigo-50/80 px-2.5 py-1.5 text-[11px] text-indigo-800 dark:bg-indigo-950/40 dark:text-indigo-200">
            Muse 反馈：{deal.exec_log}
          </div>
        )}
      </div>

      {/* Bottom Action Bar */}
      <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800/80">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => onQueueToggle(deal)}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
              execMeta
                ? execMeta.cls
                : 'bg-slate-900 text-white hover:bg-emerald-600 dark:bg-emerald-500 dark:text-slate-950 dark:hover:bg-emerald-400'
            }`}
          >
            <Bot className="h-3.5 w-3.5" />
            <span>{execMeta ? execMeta.label : '派给 Muse'}</span>
          </button>

          <a
            href={primaryLink}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-emerald-700 dark:text-slate-400 dark:hover:text-emerald-300"
          >
            <span>{deal.link_type === 'official' ? '官网' : '原帖'}</span>
            <ExternalLink className="h-3 w-3" />
          </a>

          <button
            type="button"
            onClick={() => onSelect(deal)}
            className="inline-flex items-center gap-0.5 text-xs font-medium text-slate-500 transition hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
          >
            <span>详情</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="flex items-center gap-0.5">
          <button
            type="button"
            title="收藏"
            aria-label="收藏"
            onClick={() => onAction(deal.id, 'toggle_favorite')}
            className={`rounded-lg p-1.5 transition ${
              deal.is_favorite
                ? 'bg-amber-500/15 text-amber-500'
                : 'text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200'
            }`}
          >
            <Star className={`h-4 w-4 ${deal.is_favorite ? 'fill-current' : ''}`} />
          </button>
          <button
            type="button"
            title={deal.is_claimed ? '已领取' : '标为已领'}
            aria-label="标为已领"
            onClick={() => onAction(deal.id, 'toggle_claimed')}
            className={`rounded-lg p-1.5 transition ${
              deal.is_claimed
                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                : 'text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200'
            }`}
          >
            <Check className="h-4 w-4" />
          </button>
          <button
            type="button"
            title="记入续费提醒"
            aria-label="记入续费提醒"
            onClick={() => onSetTrial(deal)}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-500/12 hover:text-rose-600 dark:hover:text-rose-400"
          >
            <AlarmClock className="h-4 w-4" />
          </button>
          <button
            type="button"
            title={deal.is_ignored ? '恢复显示' : '隐藏'}
            aria-label="隐藏"
            onClick={() => onAction(deal.id, 'toggle_ignored')}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <EyeOff className="h-4 w-4" />
          </button>
        </div>
      </div>
    </motion.article>
  )
}
