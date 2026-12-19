import React from 'react'
import { CheckCircle2, Clock, UserCheck, Wrench } from 'lucide-react'

const STEPS = [
  { key: 'submitted', label: 'Submitted', icon: Clock },
  { key: 'assigned', label: 'Assigned', icon: UserCheck },
  { key: 'in_progress', label: 'In Progress', icon: Wrench },
  { key: 'resolved', label: 'Resolved', icon: CheckCircle2 },
]

export default function StatusTimeline({ status = 'submitted' }) {
  const currentIdx = Math.max(0, STEPS.findIndex((s) => s.key === status))
  return (
    <div className="flex items-center w-full">
      {STEPS.map((step, idx) => {
        const done = idx <= currentIdx
        const Icon = step.icon
        return (
          <React.Fragment key={step.key}>
            <div className="flex flex-col items-center shrink-0">
              <div
                className={`flex h-7 w-7 items-center justify-center rounded-full border-2 text-xs transition ${
                  done
                    ? 'border-[#0b3b5b] bg-[#0b3b5b] text-white'
                    : 'border-slate-200 bg-white text-slate-400'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
              </div>
              <span className={`mt-1 text-[10px] font-medium ${done ? 'text-slate-800' : 'text-slate-400'}`}>
                {step.label}
              </span>
            </div>
            {idx < STEPS.length - 1 && (
              <div className={`h-0.5 flex-1 mx-1 -mt-4 rounded ${idx < currentIdx ? 'bg-[#0b3b5b]' : 'bg-slate-200'}`} />
            )}
          </React.Fragment>
        )
      })}
    </div>
  )
}
