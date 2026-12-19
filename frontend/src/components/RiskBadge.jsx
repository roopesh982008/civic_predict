import React from 'react'

const LEVEL_STYLES = {
  critical: 'bg-red-100 text-red-700 ring-red-600/20',
  high: 'bg-orange-100 text-orange-700 ring-orange-600/20',
  moderate: 'bg-amber-100 text-amber-800 ring-amber-600/20',
  low: 'bg-emerald-100 text-emerald-700 ring-emerald-600/20',
}

const DOT_STYLES = {
  critical: 'bg-red-600',
  high: 'bg-orange-500',
  moderate: 'bg-amber-500',
  low: 'bg-emerald-500',
}

export function RiskBadge({ level = 'low', score, showScore = true }) {
  const cls = LEVEL_STYLES[level] || LEVEL_STYLES.low
  const dot = DOT_STYLES[level] || DOT_STYLES.low
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset capitalize ${cls}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {showScore && score !== undefined && <span className="tabular-nums">{Math.round(score)}</span>}
      <span>{level}</span>
    </span>
  )
}

export function RecommendationBadge({ recommendation = 'monitor' }) {
  const map = {
    replace: 'bg-red-600 text-white',
    repair: 'bg-orange-500 text-white',
    inspect: 'bg-amber-100 text-amber-900 border border-amber-300',
    monitor: 'bg-slate-100 text-slate-700 border border-slate-200',
  }
  const labels = {
    replace: 'Replace Asset',
    repair: 'Preventive Repair',
    inspect: 'Inspect Soon',
    monitor: 'Monitor',
  }
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-semibold ${map[recommendation] || map.monitor}`}>
      {labels[recommendation] || recommendation}
    </span>
  )
}

export function StatusBadge({ status = 'submitted' }) {
  const map = {
    submitted: 'bg-slate-100 text-slate-700 ring-slate-300',
    assigned: 'bg-sky-50 text-sky-700 ring-sky-200',
    in_progress: 'bg-amber-50 text-amber-700 ring-amber-200',
    resolved: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  }
  const labels = {
    submitted: 'Submitted',
    assigned: 'Assigned',
    in_progress: 'In Progress',
    resolved: 'Resolved',
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${map[status] || map.submitted}`}>
      {labels[status] || status}
    </span>
  )
}

export function TypeBadge({ type }) {
  const map = {
    streetlight: { label: 'Streetlight', cls: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
    pothole: { label: 'Road / Pothole', cls: 'bg-stone-100 text-stone-700 border-stone-200' },
    drain: { label: 'Storm Drain', cls: 'bg-cyan-50 text-cyan-700 border-cyan-200' },
  }
  const info = map[type] || { label: type, cls: 'bg-slate-100 text-slate-700 border-slate-200' }
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${info.cls}`}>
      {info.label}
    </span>
  )
}
