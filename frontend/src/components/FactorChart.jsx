import React from 'react'

export default function FactorChart({ factors }) {
  const contributions = factors?.contributions || []
  if (!contributions.length) {
    return <p className="text-sm text-slate-500">No risk factor breakdown available yet.</p>
  }

  return (
    <div className="space-y-3">
      {contributions.map((f) => {
        const pct = Math.min(100, Math.round((f.points / Math.max(1, f.weight)) * 100))
        const barColor =
          pct >= 75 ? 'bg-red-500' : pct >= 50 ? 'bg-orange-500' : pct >= 25 ? 'bg-amber-400' : 'bg-emerald-500'
        return (
          <div key={f.key}>
            <div className="flex items-center justify-between text-xs mb-1">
              <span className="font-medium text-slate-700">{f.label}</span>
              <div className="flex items-center gap-2">
                <span className="text-slate-500">{f.raw_value}</span>
                <span className="font-semibold text-slate-900 tabular-nums w-14 text-right">
                  +{f.points} / {f.weight}
                </span>
              </div>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${barColor}`}
                style={{ width: `${Math.max(pct, 2)}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
