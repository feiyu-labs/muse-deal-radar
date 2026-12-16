import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { AlarmClock, Plus, RefreshCw, Search, SlidersHorizontal, Sparkles } from 'lucide-react'
import type { Deal } from '../types'

interface Props {
  open: boolean
  deals: Deal[]
  onClose: () => void
  onSelectDeal: (deal: Deal) => void
  onTriggerScan: (tier: 'fast' | 'full') => void
  onOpenIntake: () => void
  onOpenProfile: () => void
  onOpenTrials: () => void
}

export function CommandPalette({
  open,
  deals,
  onClose,
  onSelectDeal,
  onTriggerScan,
  onOpenIntake,
  onOpenProfile,
  onOpenTrials,
}: Props) {
  const [query, setQuery] = useState('')

  useEffect(() => {
    if (!open) setQuery('')
  }, [open])

  const filtered = query.trim()
    ? deals
        .filter((d) =>
          `${d.title_zh} ${d.vendor} ${d.offer_zh} ${d.regions}`.toLowerCase().includes(query.trim().toLowerCase())
        )
        .slice(0, 6)
    : deals.slice(0, 5)

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[12vh]">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/45 backdrop-blur-xs"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -12 }}
            transition={{ duration: 0.16 }}
            className="relative z-10 w-full max-w-xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900"
          >
            <div className="flex items-center gap-3 border-b border-slate-100 px-4 py-3 dark:border-slate-800">
              <Search className="h-4 w-4 text-slate-400" />
              <input
                autoFocus
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="搜品牌、活动，或选一个快捷操作..."
                className="w-full bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400 dark:text-white"
              />
              <kbd className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500 dark:bg-slate-800">
                ESC
              </kbd>
            </div>

            <div className="max-h-[60vh] overflow-y-auto p-2 text-xs">
              <div className="px-2 py-1 text-[10px] font-bold text-slate-400">快捷操作</div>
              <div className="grid grid-cols-2 gap-1">
                <button
                  type="button"
                  onClick={() => {
                    onTriggerScan('fast')
                    onClose()
                  }}
                  className="flex items-center gap-2 rounded-xl px-3 py-2 text-left font-medium text-slate-700 hover:bg-emerald-50 hover:text-emerald-700 dark:text-slate-200 dark:hover:bg-emerald-950/40"
                >
                  <Sparkles className="h-3.5 w-3.5 text-emerald-500" />
                  <span>AI 快扫</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onTriggerScan('full')
                    onClose()
                  }}
                  className="flex items-center gap-2 rounded-xl px-3 py-2 text-left font-medium text-slate-700 hover:bg-emerald-50 hover:text-emerald-700 dark:text-slate-200 dark:hover:bg-emerald-950/40"
                >
                  <RefreshCw className="h-3.5 w-3.5 text-teal-500" />
                  <span>全网扫描</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onOpenIntake()
                    onClose()
                  }}
                  className="flex items-center gap-2 rounded-xl px-3 py-2 text-left font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <Plus className="h-3.5 w-3.5 text-indigo-500" />
                  <span>提交新链接</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onOpenTrials()
                    onClose()
                  }}
                  className="flex items-center gap-2 rounded-xl px-3 py-2 text-left font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <AlarmClock className="h-3.5 w-3.5 text-rose-500" />
                  <span>续费提醒</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onOpenProfile()
                    onClose()
                  }}
                  className="col-span-2 flex items-center gap-2 rounded-xl px-3 py-2 text-left font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5 text-slate-500" />
                  <span>偏好设置与云端监控</span>
                </button>
              </div>

              <div className="mt-3 px-2 py-1 text-[10px] font-bold text-slate-400">相关活动（{filtered.length}）</div>
              <div className="space-y-1">
                {filtered.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => {
                      onSelectDeal(d)
                      onClose()
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left transition hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-slate-800 dark:text-slate-100">{d.title_zh}</div>
                      <div className="truncate text-[11px] text-slate-400">
                        {d.vendor} · {d.value_text} · {d.regions}
                      </div>
                    </div>
                    <span className="shrink-0 rounded-md bg-emerald-500/12 px-2 py-0.5 font-bold text-emerald-700 tabular-nums dark:text-emerald-300">
                      {d.fit_score}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
