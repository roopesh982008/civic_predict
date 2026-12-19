import React, { useEffect, useState } from 'react'
import { Database, Play, UploadCloud } from 'lucide-react'
import Layout from '../components/Layout'
import { apiRequest, formatDateTime, ROLE_LABELS } from '../lib/api'

export default function SuperAdminPage() {
  const [wards, setWards] = useState([])
  const [depts, setDepts] = useState([])
  const [users, setUsers] = useState([])
  const [imports, setImports] = useState([])
  const [runs, setRuns] = useState([])

  const [file, setFile] = useState(null)
  const [importing, setImporting] = useState(false)
  const [importResult, setImportResult] = useState(null)
  const [mode, setMode] = useState('hybrid')
  const [monsoon, setMonsoon] = useState('auto')
  const [running, setRunning] = useState(false)
  const [runResult, setRunResult] = useState(null)

  const loadAll = () => {
    apiRequest('/api/admin/wards').then((r) => setWards(r.items || [])).catch(() => {})
    apiRequest('/api/admin/departments').then((r) => setDepts(r.items || [])).catch(() => {})
    apiRequest('/api/admin/users').then((r) => setUsers(r.items || [])).catch(() => {})
    apiRequest('/api/admin/imports').then((r) => setImports(r.items || [])).catch(() => {})
    apiRequest('/api/risk/runs').then((r) => setRuns(r.items || [])).catch(() => {})
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleImport = async (e) => {
    e.preventDefault()
    if (!file) return
    setImporting(true)
    setImportResult(null)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const res = await apiRequest('/api/admin/import-complaints', { method: 'POST', body: fd })
      setImportResult(res)
      setFile(null)
      loadAll()
    } finally {
      setImporting(false)
    }
  }

  const triggerScoring = async () => {
    setRunning(true)
    setRunResult(null)
    try {
      const res = await apiRequest('/api/risk/run', {
        method: 'POST',
        body: JSON.stringify({
          mode,
          retrain: true,
          monsoon_override: monsoon === 'auto' ? null : monsoon === 'on',
        }),
      })
      setRunResult(res)
      loadAll()
    } finally {
      setRunning(false)
    }
  }

  return (
    <Layout
      title="Super Admin & Data Onboarding"
      subtitle="Bulk CSV/Excel import, ML scoring scheduler controls, wards, departments & users"
    >
      <div className="grid gap-6 lg:grid-cols-2 mb-6">
        {/* CSV/Excel Bulk Import Tool */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <UploadCloud className="h-5 w-5 text-[#0b3b5b]" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">Historical Data Import (CSV / Excel)</h2>
              <p className="text-xs text-slate-500">
                Columns: <code>category, title, description, lat, lng, severity, status, created_at</code>
              </p>
            </div>
          </div>

          <form onSubmit={handleImport} className="space-y-3">
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-slate-800 hover:file:bg-slate-200"
            />
            <button
              type="submit"
              disabled={!file || importing}
              className="rounded-lg bg-[#0b3b5b] px-4 py-2 text-xs font-semibold text-white hover:bg-[#09304a] disabled:opacity-50"
            >
              {importing ? 'Importing rows...' : 'Upload & Auto-Link to Assets'}
            </button>
          </form>

          {importResult && (
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900">
              Imported <strong>{importResult.rows_imported}</strong> / {importResult.rows_total} rows from{' '}
              <code>{importResult.filename}</code> ({importResult.rows_skipped} skipped).
            </div>
          )}

          {imports.length > 0 && (
            <div className="border-t border-slate-100 pt-3">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">Recent Imports</div>
              <div className="space-y-1.5 text-xs">
                {imports.slice(0, 4).map((l) => (
                  <div key={l.id} className="flex items-center justify-between text-slate-600">
                    <span className="truncate max-w-[220px] font-medium">{l.filename}</span>
                    <span>{l.rows_imported}/{l.rows_total} rows · {formatDateTime(l.created_at)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* ML Prediction Engine Controls */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-teal-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">ML Prediction Service Runner</h2>
              <p className="text-xs text-slate-500">
                Normally triggered nightly via <code>ml_service/scheduler.py</code>; run on-demand here.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-700">Scoring Mode</label>
              <select value={mode} onChange={(e) => setMode(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option value="hybrid">Hybrid (60% Rule + 40% ML)</option>
                <option value="rule_only">Stage 1 Rule-Based Only</option>
                <option value="ml_only">Stage 2 Random Forest Only</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Seasonal Factor</label>
              <select value={monsoon} onChange={(e) => setMonsoon(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option value="auto">Auto (by month)</option>
                <option value="on">Simulate Monsoon Risk</option>
                <option value="off">Dry Season Baseline</option>
              </select>
            </div>
          </div>

          <button
            onClick={triggerScoring}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? 'Running pipeline...' : 'Run Scoring Pipeline Now'}
          </button>

          {runResult && (
            <div className="rounded-xl bg-teal-50 border border-teal-200 p-3 text-xs text-teal-900">
              Completed <code>{runResult.run_id}</code>: {runResult.assets_scored} assets scored,{' '}
              <strong>{runResult.critical_count}</strong> critical, {runResult.hotspots_detected} hotspots ({runResult.duration_ms}ms).
            </div>
          )}

          <div className="border-t border-slate-100 pt-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">Recent Runs</div>
            <div className="space-y-1.5 text-xs">
              {runs.slice(0, 4).map((r) => (
                <div key={r.run_id} className="flex items-center justify-between text-slate-600">
                  <span className="font-mono text-[11px]">{r.mode} · {r.assets_scored} assets</span>
                  <span>{r.critical_count} critical · {r.duration_ms}ms</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Wards, Departments & Users */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Wards ({wards.length})</h3>
          <div className="space-y-2.5 text-xs">
            {wards.map((w) => (
              <div key={w.id} className="rounded-lg bg-slate-50 p-3 border border-slate-100">
                <div className="font-bold text-slate-900">{w.code} — {w.name}</div>
                <div className="text-slate-500 mt-0.5">{w.asset_count} assets · Avg risk {w.avg_risk_score}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Departments ({depts.length})</h3>
          <div className="space-y-2.5 text-xs">
            {depts.map((d) => (
              <div key={d.id} className="rounded-lg bg-slate-50 p-3 border border-slate-100">
                <div className="font-bold text-slate-900">{d.name}</div>
                <div className="text-slate-500 mt-0.5">Head: {d.head_name} · SLA: {d.sla_hours}h</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Users ({users.length})</h3>
          <div className="space-y-2 max-h-72 overflow-y-auto text-xs">
            {users.map((u) => (
              <div key={u.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 border border-slate-100">
                <div className="min-w-0">
                  <div className="truncate font-semibold text-slate-900">{u.name}</div>
                  <div className="text-[10px] text-slate-500">{u.phone_masked}</div>
                </div>
                <span className="rounded bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-700 border border-slate-200">
                  {ROLE_LABELS[u.role] || u.role}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Layout>
  )
}
