import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Flame, Layers, RefreshCw, X } from 'lucide-react'
import Layout from '../components/Layout'
import RiskMap from '../components/RiskMap'
import FactorChart from '../components/FactorChart'
import { RecommendationBadge, RiskBadge, TypeBadge } from '../components/RiskBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export default function RiskMapPage() {
  const { user } = useAuth()
  const [wards, setWards] = useState([])
  const [wardId, setWardId] = useState('')
  const [assetType, setAssetType] = useState('')
  const [minScore, setMinScore] = useState(0)
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [showHotspots, setShowHotspots] = useState(true)

  const [data, setData] = useState({ assets: [], hotspots: [], counts: {}, latest_run: null })
  const [selected, setSelected] = useState(null)
  const [running, setRunning] = useState(false)

  const canRunEngine = user && (user.role === 'officer' || user.role === 'super_admin')

  const loadMap = () => {
    const params = new URLSearchParams()
    if (wardId) params.set('ward_id', wardId)
    if (assetType) params.set('asset_type', assetType)
    if (minScore > 0) params.set('min_score', String(minScore))
    apiRequest(`/api/risk/map?${params.toString()}`)
      .then((res) => {
        setData(res)
        if (!selected && res.assets?.length) {
          const hero = res.assets.find((a) => a.asset_code === 'SL-2231')
          if (hero) setSelected(hero)
        }
      })
      .catch(() => {})
  }

  useEffect(() => {
    apiRequest('/api/admin/wards').then((r) => setWards(r.items || [])).catch(() => {})
  }, [])

  useEffect(() => {
    loadMap()
  }, [wardId, assetType, minScore])

  const rerun = async (mode = 'hybrid') => {
    setRunning(true)
    try {
      await apiRequest('/api/risk/run', {
        method: 'POST',
        body: JSON.stringify({ mode, retrain: true }),
      })
      loadMap()
    } finally {
      setRunning(false)
    }
  }

  return (
    <Layout
      title="Civic Risk Map"
      subtitle="Interactive spatial risk intelligence with explainable scoring & DBSCAN hotspots"
      actions={
        canRunEngine && (
          <button
            onClick={() => rerun('hybrid')}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0b3b5b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#09304a] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${running ? 'animate-spin' : ''}`} />
            {running ? 'Recalculating...' : 'Re-run ML Scoring'}
          </button>
        )
      }
    >
      {/* Filters & Layer toggles */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={wardId}
            onChange={(e) => setWardId(e.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="">All Wards</option>
            {wards.map((w) => (
              <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
            ))}
          </select>

          <select
            value={assetType}
            onChange={(e) => setAssetType(e.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="">All Asset Types</option>
            <option value="streetlight">Streetlights</option>
            <option value="pothole">Roads / Potholes</option>
            <option value="drain">Storm Drains</option>
          </select>

          <div className="flex items-center gap-2 px-2 text-xs text-slate-600">
            <span>Min score: <strong>{minScore}</strong></span>
            <input
              type="range"
              min={0}
              max={85}
              step={5}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-24 accent-[#0b3b5b]"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setShowHeatmap((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold border transition ${
              showHeatmap ? 'bg-orange-50 border-orange-300 text-orange-800' : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            <Flame className="h-3.5 w-3.5" /> Heatmap
          </button>
          <button
            onClick={() => setShowHotspots((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold border transition ${
              showHotspots ? 'bg-red-50 border-red-300 text-red-800' : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            <Layers className="h-3.5 w-3.5" /> DBSCAN Hotspots ({data.hotspots?.length || 0})
          </button>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        <div className={selected ? 'lg:col-span-8' : 'lg:col-span-12'}>
          <RiskMap
            assets={data.assets}
            hotspots={data.hotspots}
            showHeatmap={showHeatmap}
            showHotspots={showHotspots}
            heightClass="h-[620px]"
            selectedAssetId={selected?.id}
            onSelectAsset={setSelected}
          />
          <div className="mt-2 flex flex-wrap items-center justify-between text-[11px] text-slate-500 px-1">
            <span>
              Showing <strong>{data.assets.length}</strong> assets ·{' '}
              Critical: <strong className="text-red-600">{data.counts?.critical || 0}</strong> ·{' '}
              High: <strong className="text-orange-600">{data.counts?.high || 0}</strong> ·{' '}
              Moderate: <strong className="text-amber-600">{data.counts?.moderate || 0}</strong> ·{' '}
              Low: <strong className="text-emerald-600">{data.counts?.low || 0}</strong>
            </span>
            {data.latest_run && (
              <span>
                Latest run: <strong>{data.latest_run.mode}</strong> · {data.latest_run.model_metrics?.model || 'hybrid'}
                {data.latest_run.model_metrics?.cv_roc_auc
                  ? ` (CV AUC ${data.latest_run.model_metrics.cv_roc_auc})`
                  : ''}
              </span>
            )}
          </div>
        </div>

        {/* Explainability Drawer */}
        {selected && (
          <div className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col gap-4 max-h-[650px] overflow-y-auto">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-mono text-xs font-bold text-[#0b3b5b]">#{selected.asset_code}</span>
                  <TypeBadge type={selected.asset_type} />
                </div>
                <h2 className="text-base font-bold text-slate-900">{selected.name}</h2>
                <p className="text-xs text-slate-500">{selected.address || selected.ward_name}</p>
              </div>
              <button onClick={() => setSelected(null)} className="text-slate-400 hover:text-slate-700">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center border border-slate-100">
              <div>
                <div className="text-[10px] uppercase tracking-wider text-slate-500">Hybrid Risk</div>
                <div className="text-xl font-extrabold text-slate-900 tabular-nums">{Math.round(selected.score)}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase tracking-wider text-slate-500">Stage 1 Rule</div>
                <div className="text-xl font-bold text-slate-700 tabular-nums">{Math.round(selected.rule_score)}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase tracking-wider text-slate-500">ML 30d Prob</div>
                <div className="text-xl font-bold text-[#0b3b5b] tabular-nums">
                  {selected.ml_probability_30d !== null ? `${Math.round(selected.ml_probability_30d * 100)}%` : '—'}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <RiskBadge level={selected.risk_level} showScore={false} />
                <RecommendationBadge recommendation={selected.recommendation} />
              </div>
              <p className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700 leading-relaxed">
                {selected.recommendation_reason}
              </p>
            </div>

            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
                Why is this score {Math.round(selected.score)}? (Explainability)
              </h3>
              <FactorChart factors={selected.factors} />
            </div>

            <Link
              to={`/assets/${selected.id}`}
              className="mt-auto inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#0b3b5b] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#09304a]"
            >
              Open Full Asset Lifecycle <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}
      </div>
    </Layout>
  )
}
