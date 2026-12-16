import { motion } from 'framer-motion'
import { ArrowUpRight, ChevronRight, Crown, Sparkles } from 'lucide-react'
import type { AiNewsItem, Deal } from '../types'

interface Props {
  spotlight: Deal | null
  headlineNews: AiNewsItem | null
  newsTotal: number
  onSelectDeal: (deal: Deal) => void
  onOpenNews: () => void
}

export function SpotlightBar({ spotlight, headlineNews, newsTotal, onSelectDeal, onOpenNews }: Props) {
  return (
    <div className="space-y-2.5">
      {spotlight && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          onClick={() => onSelectDeal(spotlight)}
          className="group flex cursor-pointer flex-col justify-between gap-2 rounded-2xl border border-amber-200/80 bg-gradient-to-r from-amber-50/90 via-white to-emerald-50/70 px-4 py-3 shadow-xs transition hover:border-amber-300 hover:shadow-md dark:border-amber-500/25 dark:from-amber-950/30 dark:via-slate-900/90 dark:to-emerald-950/25 sm:flex-row sm:items-center"
        >
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-600 dark:text-amber-400">
              <Crown className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold">
                <span className="text-amber-700 dark:text-amber-400">最值得先领</span>
                <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-emerald-700 tabular-nums dark:text-emerald-300">
                  匹配 {spotlight.fit_score}
                </span>
                <span className="rounded-full bg-slate-900/6 px-2 py-0.5 text-slate-600 dark:bg-white/10 dark:text-slate-300">
                  {spotlight.exec_priority} 优先级
                </span>
              </div>
              <p className="mt-0.5 truncate text-sm font-bold text-slate-900 group-hover:text-emerald-700 dark:text-white dark:group-hover:text-emerald-300">
                {spotlight.title_zh}
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
            <span className="max-w-[200px] truncate">{spotlight.value_text || '查看详情'}</span>
            <ArrowUpRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </div>
        </motion.div>
      )}

      {headlineNews && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.04 }}
          onClick={onOpenNews}
          className="group flex cursor-pointer flex-col justify-between gap-2 rounded-2xl border border-indigo-200/75 bg-white/90 px-4 py-3 shadow-xs transition hover:border-indigo-300 hover:shadow-md dark:border-indigo-500/25 dark:bg-slate-900/80 sm:flex-row sm:items-center"
        >
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/12 text-indigo-600 dark:text-indigo-400">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-slate-400">
                <span className="font-semibold text-indigo-600 dark:text-indigo-400">AI 最新动态</span>
                <span>·</span>
                <span>{headlineNews.vendor || headlineNews.source_name}</span>
                <span>·</span>
                <span className="tabular-nums">{headlineNews.published_at.slice(0, 10)}</span>
              </div>
              <p className="mt-0.5 truncate text-sm font-semibold text-slate-800 group-hover:text-indigo-600 dark:text-slate-100 dark:group-hover:text-indigo-300">
                {headlineNews.title}
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400">
            <span className="tabular-nums">全部 {newsTotal} 条</span>
            <ChevronRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
          </div>
        </motion.div>
      )}
    </div>
  )
}
