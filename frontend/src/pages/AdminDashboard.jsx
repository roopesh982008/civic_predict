import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertOctagon,
  ArrowRight,
  Clock,
  IndianRupee,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from 'lucide-react'
import Layout from '../components/Layout'
import RiskMap from '../components/RiskMap'
import { RecommendationBadge, RiskBadge, TypeBadge } from '../components/RiskBadge'
import { apiRequest, formatINR } from '../lib/api'

export default function AdminDashboard() {
  const [summary, setSummary] = useState(null)
  const [mapData, setMapData] = useState({ assets: [], hotspots: [] })
  const [priority, setPriority] = useState([])
  const [running, setRunning] = useState(false)
  const [notice, setNotice] = useState('')

  const loadAll = async () => {
    const [sumRes, mapRes, priRes] = await Promise.all([
      apiRequest('/api/analytics/summary'),
      apiRequest('/api/risk/map'),
      apiRequest('/api/risk/priority-list?limit=8'),
    ])
    setSummary(sumRes)
    setMapData(mapRes)
    setPriority(priRes.items || [])
  }

  useEffect(() => {
    loadAll().catch(() => {})
  }, [])

  const runPrediction = async () => {
    setRunning(true)
    setNotice('')
    try {
      const res = await apiRequest('/api/risk/run', {
        method: 'POST',
        body: JSON.stringify({ mode: 'hybrid', retrain: true }),
      })
      setNotice(
        `Scored ${res.assets_scored} assets (${res.critical_count} critical, ${res.hotspots_detected} hotspots) in ${res.duration_ms}ms.`
      )
      await loadAll()
    } catch (err) {
      setNotice(err.message)
    } finally {
      setRunning(false)
    }
  }

  const k = summary?.kpis || {}

  return (
    <Layout
      title="Municipal Officer Dashboard"
      subtitle="Proactive risk intelligence across wards, assets & maintenance economics"
      actions={
        <button
          onClick={runPrediction}
          disabled={running}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#0b3b5b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#09304a] disabled:opacity-60 transition"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${running ? 'animate-spin' : ''}`} />
          {running ? 'Scoring...' : 'Run Prediction Engine'}
        </button>
      }
    >
      {notice && (
        <div className="mb-4 rounded-xl border border-teal-200 bg-teal-50 px-4 py-2.5 text-xs font-medium text-teal-900">
          {notice}
        </div>
      )}

      {/* KPI cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 mb-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Critical / High Risk Assets</span>
            <AlertOctagon className="h-4 w-4 text-red-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-900 tabular-nums">
              {(k.critical_assets || 0) + (k.high_risk_assets || 0)}
            </span>
            <span className="text-xs font-semibold text-red-600">
              {k.critical_assets || 0} critical
            </span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500">Out of {k.total_assets || 0} tracked assets</div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Replace Recommendations</span>
            <ShieldAlert className="h-4 w-4 text-orange-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-900 tabular-nums">
              {k.replace_recommendations || 0}
            </span>
            <span className="text-xs text-slate-500">chronic assets</span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Est. savings: <strong className="text-emerald-700">{formatINR(k.estimated_annual_savings_inr)}/yr</strong>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Open Complaints</span>
            <Wrench className="h-4 w-4 text-sky-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-900 tabular-nums">
              {k.open_complaints || 0}
            </span>
            <span className="text-xs text-slate-500">of {k.total_complaints || 0}</span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Repeat-failure rate: <strong>{k.repeat_failure_rate_pct || 0}%</strong>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Avg Resolution Time</span>
            <Clock className="h-4 w-4 text-teal-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-900 tabular-nums">
              {k.avg_resolution_hours || 0}h
            </span>
            <span className="text-xs text-slate-500">mean SLA</span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500 inline-flex items-center gap-1">
            <IndianRupee className="h-3 w-3" /> Repair spend: {formatINR(k.total_maintenance_spend_inr)}
          </div>
        </div>
      </div>

      {/* Main split: Live Risk Map + Priority Assets */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Live Civic Risk Map</h2>
              <p className="text-xs text-slate-500">
                Color-coded infrastructure risk &amp; DBSCAN spatial hotspot clusters
              </p>
            </div>
            <Link to="/risk-map" className="inline-flex items-center gap-1 text-xs font-semibold text-[#0b3b5b] hover:underline">
              Full screen <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <RiskMap
            assets={mapData.assets}
            hotspots={mapData.hotspots}
            showHeatmap
            showHotspots
            heightClass="h-[420px]"
          />
        </div>

        <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Top Priority Assets</h2>
              <p className="text-xs text-slate-500">Inspect or replace these first</p>
            </div>
            <Link to="/priority" className="inline-flex items-center gap-1 text-xs font-semibold text-[#0b3b5b] hover:underline">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="divide-y divide-slate-100 flex-1 overflow-y-auto">
            {priority.map((item) => (
              <Link
                key={item.asset_id}
                to={`/assets/${item.asset_id}`}
                className="block py-3 hover:bg-slate-50 -mx-2 px-2 rounded-lg transition"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-slate-900">#{item.asset_code}</span>
                      <TypeBadge type={item.asset_type} />
                      <span className="text-[11px] text-slate-500">{item.ward_code}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.recommendation_reason}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1.5 shrink-0">
                    <RiskBadge level={item.risk_level} score={item.score} />
                    <RecommendationBadge recommendation={item.recommendation} />
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </div>

      {/* Ward overview strip */}
      {summary?.by_ward?.length > 0 && (
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {summary.by_ward.map((w) => (
            <div key={w.ward_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex items-center justify-between">
              <div>
                <div className="text-xs font-bold text-[#0b3b5b]">{w.ward_code}</div>
                <div className="text-sm font-semibold text-slate-900">{w.ward_name.replace(/^Ward \d+ - /, '')}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {w.assets} assets · {w.open} open / {w.complaints} total
                </div>
              </div>
              <div className="text-right">
                <div className="text-[10px] uppercase tracking-wider text-slate-400">Avg Risk</div>
                <div className="text-2xl font-extrabold text-slate-900 tabular-nums">{w.avg_risk}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Layout>
  )
}
