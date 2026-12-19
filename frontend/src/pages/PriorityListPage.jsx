import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Download } from 'lucide-react'
import Layout from '../components/Layout'
import { RecommendationBadge, RiskBadge, TypeBadge } from '../components/RiskBadge'
import { apiRequest, downloadFile, formatINR } from '../lib/api'

export default function PriorityListPage() {
  const [items, setItems] = useState([])
  const [wards, setWards] = useState([])
  const [wardId, setWardId] = useState('')
  const [assetType, setAssetType] = useState('')
  const [recommendation, setRecommendation] = useState('')

  useEffect(() => {
    apiRequest('/api/admin/wards').then((r) => setWards(r.items || [])).catch(() => {})
  }, [])

  useEffect(() => {
    const p = new URLSearchParams({ limit: '120' })
    if (wardId) p.set('ward_id', wardId)
    if (assetType) p.set('asset_type', assetType)
    if (recommendation) p.set('recommendation', recommendation)
    apiRequest(`/api/risk/priority-list?${p.toString()}`)
      .then((res) => setItems(res.items || []))
      .catch(() => {})
  }, [wardId, assetType, recommendation])

  return (
    <Layout
      title="Priority Maintenance List"
      subtitle="Assets ranked by predicted risk score with repair-vs-replace lifecycle recommendations"
      actions={
        <button
          onClick={() => downloadFile('/api/analytics/export/priority.csv', 'civicpredict_priority_report.csv')}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" /> Export CSV
        </button>
      }
    >
      <div className="mb-4 flex flex-wrap gap-2.5">
        <select value={wardId} onChange={(e) => setWardId(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium">
          <option value="">All Wards</option>
          {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
        </select>
        <select value={assetType} onChange={(e) => setAssetType(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium">
          <option value="">All Asset Types</option>
          <option value="streetlight">Streetlights</option>
          <option value="pothole">Roads / Potholes</option>
          <option value="drain">Storm Drains</option>
        </select>
        <select value={recommendation} onChange={(e) => setRecommendation(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium">
          <option value="">All Actions</option>
          <option value="replace">Replace Asset</option>
          <option value="repair">Preventive Repair</option>
          <option value="inspect">Inspect Soon</option>
          <option value="monitor">Monitor</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">Rank</th>
              <th className="px-4 py-3">Asset</th>
              <th className="px-4 py-3">Ward</th>
              <th className="px-4 py-3">Risk Score</th>
              <th className="px-4 py-3">ML 30d Prob</th>
              <th className="px-4 py-3">Failures (6m)</th>
              <th className="px-4 py-3">6m Repair Spend</th>
              <th className="px-4 py-3">Recommendation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((item, idx) => (
              <tr key={item.asset_id} className="hover:bg-slate-50/80 transition">
                <td className="px-4 py-3 font-bold text-slate-400 tabular-nums">#{idx + 1}</td>
                <td className="px-4 py-3">
                  <Link to={`/assets/${item.asset_id}`} className="font-mono font-bold text-[#0b3b5b] hover:underline">
                    #{item.asset_code}
                  </Link>
                  <div className="mt-0.5 flex items-center gap-1.5">
                    <TypeBadge type={item.asset_type} />
                    <span className="text-slate-500 truncate max-w-[200px]">{item.name}</span>
                  </div>
                </td>
                <td className="px-4 py-3 font-medium text-slate-700">{item.ward_code}</td>
                <td className="px-4 py-3"><RiskBadge level={item.risk_level} score={item.score} /></td>
                <td className="px-4 py-3 font-semibold text-slate-800 tabular-nums">
                  {item.ml_probability_30d !== null ? `${Math.round(item.ml_probability_30d * 100)}%` : '—'}
                </td>
                <td className="px-4 py-3 tabular-nums">
                  <span className={item.complaints_last_180d >= 4 ? 'font-bold text-red-600' : 'text-slate-700'}>
                    {item.complaints_last_180d}
                  </span>
                  <span className="text-slate-400"> ({item.repeat_failure_count} repeat)</span>
                </td>
                <td className="px-4 py-3 tabular-nums text-slate-700">
                  {formatINR(item.repair_cost_180d_inr)}
                  <div className="text-[10px] text-slate-400">Repl: {formatINR(item.replacement_cost_inr)}</div>
                </td>
                <td className="px-4 py-3">
                  <RecommendationBadge recommendation={item.recommendation} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Layout>
  )
}
