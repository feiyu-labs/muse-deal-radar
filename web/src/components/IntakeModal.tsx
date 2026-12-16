import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import { Link2, Loader2, Sparkles, X } from 'lucide-react'
import type { CategoryMeta } from '../types'

interface Props {
  open: boolean
  categories: CategoryMeta[]
  onClose: () => void
  onSubmit: (payload: {
    url: string
    title?: string
    category?: string
    notes?: string
    live_verify: boolean
    enqueue: boolean
  }) => Promise<void>
}

export function IntakeModal({ open, categories, onClose, onSubmit }: Props) {
  const [url, setUrl] = useState('')
  const [title, setTitle] = useState('')
  const [category, setCategory] = useState('')
  const [notes, setNotes] = useState('')
  const [liveVerify, setLiveVerify] = useState(true)
  const [enqueue, setEnqueue] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!url.trim()) return
    setLoading(true)
    setError('')
    try {
      await onSubmit({
        url: url.trim(),
        title: title.trim() || undefined,
        category: category || undefined,
        notes: notes.trim() || undefined,
        live_verify: liveVerify,
        enqueue,
      })
      setUrl('')
      setTitle('')
      setNotes('')
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : '提交失败')
    } finally {
      setLoading(false)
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
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            className="relative z-10 w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                  <Link2 className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">提交新链接</h3>
                  <p className="text-xs text-slate-500">粘贴官网或社区链接，自动核实真伪并判断是否可交给 Muse 去领</p>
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

            <form onSubmit={handleSubmit} className="mt-5 space-y-3.5 text-sm">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">活动链接 *</label>
                <input
                  type="url"
                  required
                  placeholder="https://..."
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm outline-none transition focus:border-emerald-500 focus:bg-white dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">标题（留空自动读取）</label>
                  <input
                    type="text"
                    placeholder="如：Claude API 新户送 25 美元"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs outline-none focus:border-emerald-500 focus:bg-white dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">分类（可选）</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs outline-none focus:border-emerald-500 focus:bg-white dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    <option value="">自动识别</option>
                    {categories.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.zh}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">备注或优惠码（可选）</label>
                <textarea
                  rows={2}
                  placeholder="比如：需要美区 IP，优惠码 SAVE50"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs outline-none focus:border-emerald-500 focus:bg-white dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>

              <div className="space-y-2">
                <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-emerald-200/70 bg-emerald-50/60 px-3.5 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-500/25 dark:bg-emerald-950/30 dark:text-emerald-200">
                  <input
                    type="checkbox"
                    checked={liveVerify}
                    onChange={(e) => setLiveVerify(e.target.checked)}
                    className="h-4 w-4 rounded accent-emerald-600"
                  />
                  <span>立即打开原页面核实内容和领取条件</span>
                </label>
                <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-indigo-200/70 bg-indigo-50/60 px-3.5 py-2.5 text-xs font-medium text-indigo-800 dark:border-indigo-500/25 dark:bg-indigo-950/30 dark:text-indigo-200">
                  <input
                    type="checkbox"
                    checked={enqueue}
                    onChange={(e) => setEnqueue(e.target.checked)}
                    className="h-4 w-4 rounded accent-indigo-600"
                  />
                  <span>核实后直接加入 Muse 待领队列</span>
                </label>
              </div>

              {error && <p className="text-xs font-medium text-rose-600">{error}</p>}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl px-4 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-bold text-white shadow-sm shadow-emerald-600/25 transition hover:bg-emerald-500 disabled:opacity-60"
                >
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  <span>{loading ? '正在核实...' : '核实并保存'}</span>
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
