import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Wrench } from 'lucide-react'
import Layout from '../components/Layout'
import FactorChart from '../components/FactorChart'
import { RecommendationBadge, RiskBadge, StatusBadge, TypeBadge } from '../components/RiskBadge'
import { apiRequest, formatDate, formatINR } from '../lib/api'

export default function AssetDetailPage() {
  const { id } = useParams()
  const [asset, setAsset] = useState(null)

  useEffect(() => {
    apiRequest(`/api/assets/${id}`).then(setAsset).catch(() => {})
  }, [id])

  if (!asset) {
    return (
      <Layout title="Asset Lifecycle" subtitle="Loading asset record...">
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading asset intelligence...
        </div>
      </Layout>
    )
  }

  const lr = asset.latest_risk

  return (
    <Layout
      title={`Asset #${asset.asset_code}`}
      subtitle={asset.name}
      actions={
        <Link to="/assets" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Registry
        </Link>
      }
    >
      {/* Top summary */}
      <div className="grid gap-5 lg:grid-cols-12 mb-6">
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <TypeBadge type={asset.asset_type} />
              <span className="text-xs font-medium text-slate-500">{asset.ward_name}</span>
              <span className="text-xs text-slate-400">Installed {formatDate(asset.install_date)}</span>
            </div>
            <div className="flex items-center gap-2">
              <RiskBadge level={asset.risk_level} score={asset.risk_score} />
              <RecommendationBadge recommendation={asset.recommendation} />
            </div>
          </div>

          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-800 leading-relaxed">
            <strong>Lifecycle Decision:</strong> {lr?.recommendation_reason || 'No prediction run yet.'}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="text-[10px] uppercase text-slate-500">Hybrid Score</div>
              <div className="text-2xl font-extrabold text-slate-900 tabular-nums">{Math.round(asset.risk_score)}</div>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="text-[10px] uppercase text-slate-500">Stage 1 Rule</div>
              <div className="text-2xl font-bold text-slate-700 tabular-nums">{Math.round(lr?.rule_score || 0)}</div>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="text-[10px] uppercase text-slate-500">ML 30d Prob</div>
              <div className="text-2xl font-bold text-[#0b3b5b] tabular-nums">
                {lr?.ml_probability_30d !== null && lr?.ml_probability_30d !== undefined
                  ? `${Math.round(lr.ml_probability_30d * 100)}%`
                  : '—'}
              </div>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="text-[10px] uppercase text-slate-500">Lifetime Spend</div>
              <div className="text-lg font-extrabold text-slate-900 tabular-nums mt-1">
                {formatINR(asset.total_repair_cost_inr)}
              </div>
              <div className="text-[10px] text-slate-400">Repl: {formatINR(asset.replacement_cost_inr)}</div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Risk Factor Breakdown (Explainability)</h2>
          <FactorChart factors={lr?.factors} />
        </div>
      </div>

      {/* Timelines */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            Complaint History ({asset.complaints?.length || 0})
          </h2>
          <div className="divide-y divide-slate-100 max-h-[420px] overflow-y-auto">
            {(asset.complaints || []).map((c) => (
              <div key={c.id} className="py-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#0b3b5b]">{c.complaint_code}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <span className="text-[11px] text-slate-400">{formatDate(c.created_at)}</span>
                </div>
                <div className="mt-1 text-xs font-semibold text-slate-900">{c.title}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  Severity {c.severity}/5 · {c.upvotes} upvotes
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
            <Wrench className="h-4 w-4 text-[#0b3b5b]" />
            Maintenance Log ({asset.maintenance_records?.length || 0})
          </h2>
          <div className="divide-y divide-slate-100 max-h-[420px] overflow-y-auto">
            {(asset.maintenance_records || []).map((m) => (
              <div key={m.id} className="py-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-900">{m.action}</span>
                  <span className="text-xs font-bold text-slate-800 tabular-nums">{formatINR(m.cost_inr)}</span>
                </div>
                <div className="text-[11px] text-slate-600">Cause: {m.root_cause}</div>
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>{m.contractor || 'Municipal crew'}</span>
                  <span>{formatDate(m.maintenance_date)}</span>
                </div>
                {(m.before_photo_url || m.after_photo_url) && (
                  <div className="flex gap-2 pt-1">
                    {m.before_photo_url && <img src={m.before_photo_url} alt="before" className="h-14 w-20 rounded object-cover border" />}
                    {m.after_photo_url && <img src={m.after_photo_url} alt="after" className="h-14 w-20 rounded object-cover border" />}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </Layout>
  )
}
