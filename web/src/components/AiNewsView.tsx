import { motion } from 'framer-motion'
import { ExternalLink, Flame, Newspaper } from 'lucide-react'
import type { AiNewsItem } from '../types'

interface Props {
  items: AiNewsItem[]
}

export function AiNewsView({ items }: Props) {
  if (items.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-slate-200 bg-white/60 py-16 text-center text-sm text-slate-400 dark:border-slate-800 dark:bg-slate-900/40">
        暂无 AI 资讯，点击上方「立即扫描」拉取最新一手发布动态。
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      {items.map((item, idx) => (
        <motion.a
          key={item.id}
          href={item.url}
          target="_blank"
          rel="noopener noreferrer"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.22, delay: Math.min(idx * 0.02, 0.25) }}
          className="group flex flex-col justify-between rounded-2xl border border-slate-200/85 bg-white p-4 shadow-xs transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900/85 dark:hover:border-indigo-500/40"
        >
          <div>
            <div className="flex items-center justify-between gap-2 text-[11px]">
              <div className="flex items-center gap-1.5">
                <span className="inline-flex items-center gap-1 rounded-md bg-indigo-500/12 px-2 py-0.5 font-semibold text-indigo-700 dark:text-indigo-300">
                  <Newspaper className="h-3 w-3" />
                  {item.vendor || item.source_name}
                </span>
                {item.importance >= 5 && (
                  <span className="inline-flex items-center gap-0.5 rounded-md bg-amber-500/15 px-1.5 py-0.5 font-bold text-amber-700 dark:text-amber-300">
                    <Flame className="h-3 w-3" />
                    重磅
                  </span>
                )}
              </div>
              <span className="font-mono text-slate-400 tabular-nums">{item.published_at.slice(0, 10)}</span>
            </div>
            <h3 className="mt-2 line-clamp-2 text-sm font-bold leading-snug text-slate-900 group-hover:text-indigo-600 dark:text-white dark:group-hover:text-indigo-300">
              {item.title}
            </h3>
            {item.summary && (
              <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                {item.summary}
              </p>
            )}
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px] text-slate-400 dark:border-slate-800">
            <span>{item.source_name}</span>
            <span className="inline-flex items-center gap-1 font-semibold text-indigo-600 dark:text-indigo-400">
              阅读原文
              <ExternalLink className="h-3 w-3" />
            </span>
          </div>
        </motion.a>
      ))}
    </div>
  )
}
