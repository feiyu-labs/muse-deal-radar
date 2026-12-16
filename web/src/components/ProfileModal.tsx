import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { Cloud, CheckCircle2, Loader2, SlidersHorizontal, Sparkles, X } from 'lucide-react'
import type { CategoryMeta, CloudMonitor, TrackPreset, UserProfile } from '../types'
import { api } from '../api'

interface Props {
  open: boolean
  profile: UserProfile
  categories: CategoryMeta[]
  presets: Record<string, TrackPreset>
  monitors: CloudMonitor[]
  keenableEnabled: boolean
  onClose: () => void
  onSaveProfile: (next: Partial<UserProfile>) => Promise<void>
  onMonitorsUpdated: () => Promise<void>
}

export function ProfileModal({
  open,
  profile,
  categories,
  presets,
  monitors,
  keenableEnabled,
  onClose,
  onSaveProfile,
  onMonitorsUpdated,
}: Props) {
  const [draft, setDraft] = useState<UserProfile>(profile)
  const [saving, setSaving] = useState(false)
  const [bootstrapping, setBootstrapping] = useState(false)
  const [monitorMsg, setMonitorMsg] = useState('')

  useEffect(() => {
    setDraft(profile)
  }, [profile, open])

  const toggleCat = (key: string) => {
    setDraft((prev) => {
      const exists = prev.enabled_categories.includes(key)
      const next = exists
        ? prev.enabled_categories.filter((k) => k !== key)
        : [...prev.enabled_categories, key]
      return { ...prev, preset: 'custom', enabled_categories: next.length ? next : ['ai'] }
    })
  }

  const applyPreset = (presetKey: string) => {
    const p = presets[presetKey]
    if (!p) return
    setDraft((prev) => ({
      ...prev,
      preset: presetKey,
      enabled_categories: [...p.enabled_categories],
    }))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await onSaveProfile(draft)
      onClose()
    } finally {
      setSaving(false)
    }
  }

  const handleBootstrapMonitors = async () => {
    setBootstrapping(true)
    setMonitorMsg('')
    try {
      const res = await api.bootstrapMonitors()
      setMonitorMsg(res.ok ? `已开启 ${res.monitors.length} 组云端定时监控，Muse 休眠也不会漏抓。` : res.error || '开启失败')
      await onMonitorsUpdated()
    } catch (e) {
      setMonitorMsg(e instanceof Error ? e.message : '开启失败')
    } finally {
      setBootstrapping(false)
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
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            className="relative z-10 flex max-h-[88vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                  <SlidersHorizontal className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">偏好设置与云端监控</h3>
                  <p className="text-xs text-slate-500">保存后立即重算每条优惠的匹配度，屏蔽你领不了的活动</p>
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
              {/* Presets */}
              <div>
                <h4 className="font-bold text-slate-700 dark:text-slate-200">快捷方案</h4>
                <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {Object.entries(presets).map(([k, p]) => {
                    const active = draft.preset === k
                    return (
                      <button
                        key={k}
                        type="button"
                        onClick={() => applyPreset(k)}
                        className={`rounded-2xl border p-3 text-left transition ${
                          active
                            ? 'border-emerald-500 bg-emerald-50/70 dark:border-emerald-400 dark:bg-emerald-950/35'
                            : 'border-slate-200 hover:border-slate-300 dark:border-slate-800 dark:hover:border-slate-700'
                        }`}
                      >
                        <div className="flex items-center justify-between font-bold text-slate-900 dark:text-white">
                          <span>{p.name}</span>
                          {active && <CheckCircle2 className="h-4 w-4 text-emerald-600" />}
                        </div>
                        <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{p.description}</p>
                      </button>
                    )
                  })}
                </div>
              </div>

              {/* Categories */}
              <div>
                <h4 className="font-bold text-slate-700 dark:text-slate-200">关注的分类</h4>
                <div className="mt-2 flex flex-wrap gap-2">
                  {categories.map((c) => {
                    const on = draft.enabled_categories.includes(c.key)
                    return (
                      <button
                        key={c.key}
                        type="button"
                        onClick={() => toggleCat(c.key)}
                        className={`rounded-xl border px-3 py-1.5 font-semibold transition ${
                          on
                            ? 'border-emerald-500 bg-emerald-600 text-white'
                            : 'border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
                        }`}
                      >
                        {on ? '✓ ' : '+ '}
                        {c.zh}
                      </button>
                    )
                  })}
                </div>
              </div>

              {/* Conditions */}
              <div className="grid grid-cols-1 gap-3 rounded-2xl border border-slate-200/80 bg-slate-50/60 p-4 dark:border-slate-800 dark:bg-slate-950/50 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">常用地区</label>
                  <select
                    value={draft.region}
                    onChange={(e) => setDraft((p) => ({ ...p, region: e.target.value }))}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  >
                    <option value="CN">中国大陆 / 全球通用</option>
                    <option value="HK">香港 / 海外</option>
                    <option value="US">美国</option>
                    <option value="EU">欧洲</option>
                  </select>
                </div>
                <div className="flex flex-col justify-center gap-2">
                  <label className="flex cursor-pointer items-center gap-2 font-medium text-slate-700 dark:text-slate-200">
                    <input
                      type="checkbox"
                      checked={draft.has_foreign_card}
                      onChange={(e) => setDraft((p) => ({ ...p, has_foreign_card: e.target.checked }))}
                      className="h-4 w-4 accent-emerald-600"
                    />
                    <span>有海外信用卡或 U 卡</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2 font-medium text-slate-700 dark:text-slate-200">
                    <input
                      type="checkbox"
                      checked={draft.has_edu_email}
                      onChange={(e) => setDraft((p) => ({ ...p, has_edu_email: e.target.checked }))}
                      className="h-4 w-4 accent-emerald-600"
                    />
                    <span>有学生邮箱或学生认证</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2 font-medium text-slate-700 dark:text-slate-200">
                    <input
                      type="checkbox"
                      checked={draft.allow_kyc}
                      onChange={(e) => setDraft((p) => ({ ...p, allow_kyc: e.target.checked }))}
                      className="h-4 w-4 accent-emerald-600"
                    />
                    <span>接受实名认证类活动</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2 font-medium text-indigo-700 dark:text-indigo-300">
                    <input
                      type="checkbox"
                      checked={draft.auto_enqueue_safe}
                      onChange={(e) => setDraft((p) => ({ ...p, auto_enqueue_safe: e.target.checked }))}
                      className="h-4 w-4 accent-indigo-600"
                    />
                    <span>发现高分且免绑卡优惠时，自动排给 Muse 去领</span>
                  </label>
                </div>
              </div>

              {/* Cloud Monitors */}
              <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/50 p-4 dark:border-indigo-500/25 dark:bg-indigo-950/25">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Cloud className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                    <div>
                      <div className="font-bold text-indigo-950 dark:text-indigo-200">云端防休眠监控（免费）</div>
                      <p className="text-[11px] text-indigo-700/80 dark:text-indigo-300/80">
                        在云端按计划盯盘，Muse 虚拟机休眠后醒来也能补齐全部新活动，不花额外费用
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={!keenableEnabled || bootstrapping}
                    onClick={handleBootstrapMonitors}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 font-bold text-white transition hover:bg-indigo-500 disabled:opacity-50"
                  >
                    {bootstrapping ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                    <span>{monitors.length > 0 ? '同步云端监控' : '一键免费开启'}</span>
                  </button>
                </div>

                {monitorMsg && <p className="mt-2 font-medium text-indigo-700 dark:text-indigo-300">{monitorMsg}</p>}

                {monitors.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {monitors.map((m) => (
                      <div
                        key={m.monitor_key}
                        className="flex items-center justify-between rounded-xl bg-white/80 px-3 py-2 text-[11px] dark:bg-slate-900/70"
                      >
                        <span className="font-semibold text-slate-800 dark:text-slate-200">{m.name}</span>
                        <span className="font-mono text-slate-500">
                          {m.cron_expr} · {m.status}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-slate-100 bg-slate-50/80 px-6 py-3.5 dark:border-slate-800 dark:bg-slate-900/80">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl px-4 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                取消
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-bold text-white shadow-sm shadow-emerald-600/20 transition hover:bg-emerald-500 disabled:opacity-60"
              >
                {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>保存并重算</span>
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
