import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle2, Loader2, Radio, AlertTriangle } from 'lucide-react'
import type { ScanEvent } from '../types'

interface Props {
  active: boolean
  event: ScanEvent | null
}

export function ScanProgressBar({ active, event }: Props) {
  const show = active || (event && (event.stage === 'done' || event.stage === 'error'))
  const pct = event?.step && event?.total ? Math.round((event.step / event.total) * 100) : active ? 25 : 100

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial={{ opacity: 0, height: 0, y: -6 }}
          animate={{ opacity: 1, height: 'auto', y: 0 }}
          exit={{ opacity: 0, height: 0, y: -6 }}
          transition={{ duration: 0.25 }}
          className="overflow-hidden"
        >
          <div
            className={`rounded-2xl border px-4 py-3 ${
              event?.stage === 'error'
                ? 'border-rose-300 bg-rose-50/90 text-rose-800 dark:border-rose-500/30 dark:bg-rose-950/40 dark:text-rose-200'
                : event?.stage === 'done' && !active
                  ? 'border-emerald-300/80 bg-emerald-50/80 text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-950/35 dark:text-emerald-200'
                  : 'border-emerald-200 bg-white/95 text-slate-800 shadow-xs dark:border-emerald-500/30 dark:bg-slate-900/90 dark:text-slate-100'
            }`}
          >
            <div className="flex items-center justify-between gap-3 text-xs font-medium">
              <div className="flex min-w-0 items-center gap-2">
                {active ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-emerald-600 dark:text-emerald-400" />
                ) : event?.stage === 'error' ? (
                  <AlertTriangle className="h-4 w-4 shrink-0 text-rose-500" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                )}
                <span className="truncate">{event?.message || '正在连接 Keenable 1.0 与一手情报源...'}</span>
              </div>
              <div className="flex shrink-0 items-center gap-1.5 font-mono text-[11px] opacity-75">
                <Radio className="h-3 w-3" />
                <span>{pct}%</span>
              </div>
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
              <motion.div
                className={`h-full rounded-full ${
                  event?.stage === 'error' ? 'bg-rose-500' : 'bg-gradient-to-r from-emerald-500 via-teal-400 to-emerald-500'
                }`}
                initial={{ width: '8%' }}
                animate={{ width: `${pct}%` }}
                transition={{ duration: 0.35, ease: 'easeOut' }}
              />
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
